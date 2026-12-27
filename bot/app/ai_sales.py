"""Optional AI Sales Assistant with strict function calling and deterministic fallback."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.api_client import DjangoInternalClient, InternalAPIError
from app.config import Settings
from app.i18n import escape_html, format_som

logger = logging.getLogger(__name__)

AI_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "search_products",
            "description": "Search active supermarket products by UZ/RU keyword or barcode.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "category": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_stock",
            "description": "Check live stock and price for a specific product keyword or barcode.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_order_draft",
            "description": "Prepare a draft Click & Collect order (requires user confirmation before submitting).",
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "product_id": {"type": "integer"},
                                "quantity": {"type": "integer", "minimum": 1},
                            },
                            "required": ["product_id", "quantity"],
                        },
                    },
                    "customer_name": {"type": "string"},
                    "customer_phone": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": ["items", "customer_phone"],
            },
        },
    },
]


@dataclass
class AISalesReply:
    text: str
    used_fallback: bool = False
    pending_draft: dict[str, Any] | None = None
    tool_calls: list[str] = field(default_factory=list)


def _format_products_reply(products: list[dict[str, Any]], query: str, lang: str) -> str:
    if not products:
        if lang == "ru":
            return f"По запросу «{escape_html(query)}» товары не найдены. Попробуйте другое название."
        return f"«{escape_html(query)}» bo'yicha mahsulot topilmadi. Boshqa nom bilan qidirib ko'ring."

    header = "Topilgan mahsulotlar:" if lang == "uz" else "Найденные товары:"
    lines = [f"<b>{header}</b>"]
    for p in products[:6]:
        name = p.get("name_ru") if lang == "ru" else p.get("name_uz")
        price = format_som(p.get("price", 0))
        stock = int(p.get("available_stock", 0))
        unit = p.get("unit") or "dona"
        stock_txt = (
            (f"mavjud: {stock} {unit}" if stock > 0 else "tugagan")
            if lang == "uz"
            else (f"в наличии: {stock} {unit}" if stock > 0 else "нет в наличии")
        )
        lines.append(
            f"• <b>{escape_html(name or p.get('name_uz') or '—')}</b> — {price} ({escape_html(stock_txt)}) [ID: {p.get('id')}]"
        )
    return "\n".join(lines)


async def deterministic_fallback(
    text: str,
    api_client: DjangoInternalClient,
    *,
    lang: str = "uz",
    telegram_user_id: int | None = None,
) -> AISalesReply:
    """Safe keyword catalog lookup when AI is disabled, missing key, or fails."""
    query = (text or "").strip()
    try:
        catalog = await api_client.get_catalog(search=query, telegram_user_id=telegram_user_id)
    except InternalAPIError:
        msg = (
            "Katalogga ulanib bo'lmadi. Birozdan so'ng urinib ko'ring."
            if lang == "uz"
            else "Не удалось подключиться к каталогу. Попробуйте позже."
        )
        return AISalesReply(text=msg, used_fallback=True)

    products = catalog.get("products") or []
    return AISalesReply(
        text=_format_products_reply(products, query, lang),
        used_fallback=True,
    )


async def run_ai_sales_turn(
    user_text: str,
    api_client: DjangoInternalClient,
    settings: Settings,
    *,
    lang: str = "uz",
    telegram_user_id: int | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AISalesReply:
    """Run strict function-calling turn against OpenAI-compatible API with graceful fallback."""
    if not settings.ai_bot_enabled or not settings.llm_api_key.strip():
        return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)

    system_prompt = (
        "You are Yelkadosh Market's sales assistant. Reply concisely in Uzbek (Latin) or Russian matching the user. "
        "NEVER invent prices or stock; ALWAYS call search_products or check_stock first. "
        "Use create_order_draft only when the user explicitly provides items and phone number."
    )
    endpoint = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.llm_api_key.strip()}",
        "Content-Type": "application/json",
    }
    body: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
        "tools": AI_TOOLS_SCHEMA,
        "tool_choice": "auto",
        "temperature": 0.2,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds, transport=transport) as client:
            resp = await client.post(endpoint, json=body, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.warning("AI sales LLM call failed, using deterministic fallback: %s", exc)
        return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)

    try:
        message = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)

    tool_calls = message.get("tool_calls") or []
    executed: list[str] = []
    if tool_calls:
        first = tool_calls[0]
        fn = first.get("function") or {}
        fn_name = str(fn.get("name") or "")
        try:
            args = json.loads(fn.get("arguments") or "{}")
            if not isinstance(args, dict):
                raise ValueError("tool args must be object")
        except Exception:
            return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)

        if fn_name in ("search_products", "check_stock"):
            executed.append(fn_name)
            query = str(args.get("query") or user_text).strip()
            category = args.get("category")
            try:
                catalog = await api_client.get_catalog(
                    search=query,
                    category=str(category) if category else None,
                    telegram_user_id=telegram_user_id,
                )
            except InternalAPIError:
                return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)
            return AISalesReply(
                text=_format_products_reply(catalog.get("products") or [], query, lang),
                used_fallback=False,
                tool_calls=executed,
            )

        if fn_name == "create_order_draft":
            executed.append(fn_name)
            items = args.get("items") or []
            phone = str(args.get("customer_phone") or "").strip()
            if not isinstance(items, list) or not items or not phone:
                return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)
            draft = {
                "items": [{"product_id": int(i["product_id"]), "quantity": max(1, int(i["quantity"]))} for i in items],
                "customer_name": str(args.get("customer_name") or "Telegram mijoz").strip(),
                "customer_phone": phone,
                "note": str(args.get("note") or "Telegram AI buyurtma").strip(),
            }
            lines_txt = "\n".join(f"• ID #{i['product_id']} × {i['quantity']}" for i in draft["items"])
            prompt_txt = (
                f"<b>Buyurtma qoralamasi tayyor:</b>\n{lines_txt}\nTelefon: {escape_html(phone)}\n\nTasdiqlaysizmi?"
                if lang == "uz"
                else f"<b>Черновик заказа готов:</b>\n{lines_txt}\nТелефон: {escape_html(phone)}\n\nПодтвердить?"
            )
            return AISalesReply(
                text=prompt_txt,
                used_fallback=False,
                pending_draft=draft,
                tool_calls=executed,
            )

    content = str(message.get("content") or "").strip()
    if content:
        return AISalesReply(text=escape_html(content), used_fallback=False, tool_calls=executed)

    return await deterministic_fallback(user_text, api_client, lang=lang, telegram_user_id=telegram_user_id)
