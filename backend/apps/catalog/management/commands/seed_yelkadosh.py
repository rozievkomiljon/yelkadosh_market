from datetime import time, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.catalog.models import Banner, Bundle, BundleItem, Category, Product, StockBatch
from apps.loyalty.models import CashbackTransaction, PromoCode
from apps.loyalty.services import get_cashback_balance, record_cashback_transaction
from apps.orders.models import Order, OrderItem, OrderSequence, PickupSlot
from apps.procurement.models import Supplier


def _render_product_svg(title: str, subtitle: str, bg_start: str, bg_end: str, accent: str, emoji: str) -> str:
    safe_title = escape(title[:26])
    safe_sub = escape(subtitle[:32])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 480" width="600" height="480">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg_start}"/>
      <stop offset="100%" stop-color="{bg_end}"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="42%" r="48%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.88"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="600" height="480" rx="28" fill="url(#bg)"/>
  <circle cx="515" cy="70" r="110" fill="{accent}" fill-opacity="0.12"/>
  <circle cx="75" cy="420" r="130" fill="{accent}" fill-opacity="0.10"/>
  <circle cx="300" cy="205" r="145" fill="url(#glow)"/>
  <circle cx="300" cy="200" r="108" fill="#ffffff" fill-opacity="0.72" stroke="{accent}" stroke-opacity="0.22" stroke-width="3"/>
  <text x="300" y="226" font-size="112" text-anchor="middle" font-family="Segoe UI Emoji, Apple Color Emoji, Noto Color Emoji, sans-serif">{emoji}</text>
  <rect x="44" y="346" width="512" height="94" rx="20" fill="#ffffff" fill-opacity="0.88"/>
  <text x="300" y="388" font-size="27" font-weight="700" fill="#183324" text-anchor="middle" font-family="Inter, system-ui, -apple-system, sans-serif">{safe_title}</text>
  <text x="300" y="420" font-size="17" font-weight="500" fill="#526B5C" text-anchor="middle" font-family="Inter, system-ui, -apple-system, sans-serif">{safe_sub}</text>
  <rect x="28" y="28" width="142" height="34" rx="17" fill="{accent}"/>
  <text x="99" y="50" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle" font-family="Inter, system-ui, sans-serif">YELKADOSH</text>
</svg>
"""


CATEGORIES_DATA = [
    {"slug": "sabzavot-meva", "name_uz": "Sabzavot va mevalar", "name_ru": "Овощи и фрукты", "icon": "carrot", "sort_order": 1},
    {"slug": "sut-mahsulotlari", "name_uz": "Sut mahsulotlari", "name_ru": "Молочные продукты", "icon": "milk", "sort_order": 2},
    {"slug": "non-pishiriq", "name_uz": "Non va pishiriqlar", "name_ru": "Хлеб и выпечка", "icon": "croissant", "sort_order": 3},
    {"slug": "gosht-parranda", "name_uz": "Go'sht va parranda", "name_ru": "Мясо и птица", "icon": "beef", "sort_order": 4},
    {"slug": "ichimliklar", "name_uz": "Ichimliklar", "name_ru": "Напитки", "icon": "cup-soda", "sort_order": 5},
    {"slug": "baqqollik", "name_uz": "Baqqollik", "name_ru": "Бакалея", "icon": "wheat", "sort_order": 6},
    {"slug": "shirinliklar", "name_uz": "Shirinliklar", "name_ru": "Сладости", "icon": "candy", "sort_order": 7},
]

PRODUCTS_DATA = [
    {
        "slug": "toshkent-pomidor-qizil",
        "category": "sabzavot-meva",
        "name_uz": "Toshkent qizil pomidori",
        "name_ru": "Ташкентские красные помидоры",
        "desc_uz": "Shirali, quyoshda pishgan yangi issiqxona pomidorlari. Salat va taomlar uchun ideal.",
        "desc_ru": "Сочные спелые помидоры, идеально подходят для салатов и горячих блюд.",
        "unit": "kg",
        "price": 18000,
        "old_price": 24000,
        "is_flash_sale": True,
        "is_popular": True,
        "nutrition": {"calories": 22, "protein": 1.1, "fat": 0.2, "carbs": 3.9},
        "theme": ("#FFF1F2", "#FFE4E6", "#DC2626", "🍅"),
        "batches": [(12, 2, 13000), (18, 7, 13500)],
    },
    {
        "slug": "olma-fudji-saralangan",
        "category": "sabzavot-meva",
        "name_uz": "Fudji olma (saralangan)",
        "name_ru": "Яблоки Фуджи (отборные)",
        "desc_uz": "Qarsildoq va shirin Fudji navli olmalar. Vitaminlarga boy.",
        "desc_ru": "Хрустящие сладкие яблоки сорта Фуджи. Богаты витаминами.",
        "unit": "kg",
        "price": 16500,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 52, "protein": 0.3, "fat": 0.2, "carbs": 14.0},
        "theme": ("#FEF2F2", "#ECFDF5", "#15803D", "🍎"),
        "batches": [(25, 14, 11500)],
    },
    {
        "slug": "banan-ekvador-1kg",
        "category": "sabzavot-meva",
        "name_uz": "Banan (Ekvador)",
        "name_ru": "Бананы (Эквадор)",
        "desc_uz": "Toza va yetilgan sariq bananlar, bolalar va nonushta uchun ajoyib.",
        "desc_ru": "Спелые отборные бананы для перекусов, смузи и завтраков.",
        "unit": "kg",
        "price": 23000,
        "old_price": 27000,
        "is_flash_sale": True,
        "is_popular": True,
        "nutrition": {"calories": 89, "protein": 1.1, "fat": 0.3, "carbs": 23.0},
        "theme": ("#FEFCE8", "#FEF3C7", "#CA8A04", "🍌"),
        "batches": [(4, 1, 17500)],  # low stock + expiring soon
    },
    {
        "slug": "musaffo-sut-1l",
        "category": "sut-mahsulotlari",
        "name_uz": "Tabiiy sut 3.2% (1L)",
        "name_ru": "Молоко натуральное 3.2% (1 л)",
        "desc_uz": "Pasterizatsiyalangan toza sigir suti, kundalik iste'mol uchun.",
        "desc_ru": "Пастеризованное свежее коровье молоко на каждый день.",
        "unit": "dona",
        "price": 12500,
        "old_price": 15000,
        "is_flash_sale": True,
        "is_popular": True,
        "nutrition": {"calories": 60, "protein": 3.0, "fat": 3.2, "carbs": 4.7},
        "theme": ("#EFF6FF", "#F0FDF4", "#1D4ED8", "🥛"),
        "batches": [(5, 2, 9500), (14, 10, 9800)],
    },
    {
        "slug": "qaymoq-fermer-300g",
        "category": "sut-mahsulotlari",
        "name_uz": "Fermer qaymog'i 300g",
        "name_ru": "Фермерские сливки 300 г",
        "desc_uz": "Quyuq, yumshoq ta'mli yangi qaymoq. Issiq non bilan juda mazali.",
        "desc_ru": "Густые нежные свежие сливки. Идеально с горячей лепёшкой.",
        "unit": "dona",
        "price": 19000,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 240, "protein": 2.4, "fat": 24.0, "carbs": 3.2},
        "theme": ("#FFFBEB", "#FEF3C7", "#B45309", "🧈"),
        "batches": [(3, 2, 14000)],  # low stock + expiring soon
    },
    {
        "slug": "qatiq-tabiiy-900ml",
        "category": "sut-mahsulotlari",
        "name_uz": "Uy qatig'i 900ml",
        "name_ru": "Домашний катык 900 мл",
        "desc_uz": "Tabiiy ivitilgan, quyuq va foydali qatiq.",
        "desc_ru": "Натуральный густой катык без добавок.",
        "unit": "dona",
        "price": 11000,
        "old_price": 13500,
        "is_flash_sale": False,
        "is_popular": False,
        "nutrition": {"calories": 58, "protein": 2.9, "fat": 3.0, "carbs": 4.2},
        "theme": ("#F0FDF4", "#E0F2FE", "#0F766E", "🥣"),
        "batches": [(15, 6, 8000)],
    },
    {
        "slug": "samarqand-non-issiq",
        "category": "non-pishiriq",
        "name_uz": "Issiq tandir non",
        "name_ru": "Горячая тандырная лепёшка",
        "desc_uz": "Har kuni ertalab tandirda yopiladigan sedana sepilgan an'anaviy non.",
        "desc_ru": "Свежая традиционная лепёшка с кунжутом прямо из тандыра.",
        "unit": "dona",
        "price": 5500,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 265, "protein": 8.5, "fat": 1.2, "carbs": 54.0},
        "theme": ("#FFFBEB", "#FFEDD5", "#C2410C", "🫓"),
        "batches": [(30, 1, 3500)],  # expiring soon
    },
    {
        "slug": "kruassan-shokoladli",
        "category": "non-pishiriq",
        "name_uz": "Shokoladli kruassan",
        "name_ru": "Круассан с шоколадом",
        "desc_uz": "Qatlamli yumshoq xamir va quyuq shokolad nachinkali nonushta pishirig'i.",
        "desc_ru": "Слоёная выпечка с нежной шоколадной начинкой к кофе и чаю.",
        "unit": "dona",
        "price": 9000,
        "old_price": 12000,
        "is_flash_sale": True,
        "is_popular": False,
        "nutrition": {"calories": 406, "protein": 8.2, "fat": 21.0, "carbs": 45.0},
        "theme": ("#FEF3C7", "#FDE68A", "#92400E", "🥐"),
        "batches": [(4, 2, 6000)],  # low stock + expiring soon
    },
    {
        "slug": "mol-goshti-lahm-1kg",
        "category": "gosht-parranda",
        "name_uz": "Mol go'shti (lahm, halol)",
        "name_ru": "Говядина (мякоть, халяль)",
        "desc_uz": "Suyaksiz, yangi so'yilgan halol mol go'shti. Osh va qovurma uchun a'lo.",
        "desc_ru": "Свежая бескостная мякоть говядины халяль. Идеально для плова.",
        "unit": "kg",
        "price": 108000,
        "old_price": 118000,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 210, "protein": 20.0, "fat": 14.0, "carbs": 0.0},
        "theme": ("#FEF2F2", "#FEE2E2", "#991B1B", "🥩"),
        "batches": [(10, 3, 92000)],
    },
    {
        "slug": "tovuq-file-1kg",
        "category": "gosht-parranda",
        "name_uz": "Tovuq filesi (halol)",
        "name_ru": "Куриное филе (халяль)",
        "desc_uz": "Parhez uchun juda foydali, yangi sovutilgan tovuq ko'krak filesi.",
        "desc_ru": "Свежее охлаждённое куриное филе для правильного питания.",
        "unit": "kg",
        "price": 49000,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 110, "protein": 23.0, "fat": 1.8, "carbs": 0.0},
        "theme": ("#FFF7ED", "#FFEDD5", "#EA580C", "🍗"),
        "batches": [(0, 4, 39000)],  # intentionally out of stock
    },
    {
        "slug": "apelsin-sharbat-1l",
        "category": "ichimliklar",
        "name_uz": "Apelsin sharbati 100% (1L)",
        "name_ru": "Апельсиновый сок 100% (1 л)",
        "desc_uz": "Shakar qo'shilmagan, tabiiy meva sharbati.",
        "desc_ru": "Натуральный фруктовый сок без добавления сахара.",
        "unit": "dona",
        "price": 17500,
        "old_price": 21000,
        "is_flash_sale": True,
        "is_popular": True,
        "nutrition": {"calories": 45, "protein": 0.7, "fat": 0.2, "carbs": 10.4},
        "theme": ("#FFF7ED", "#FEF08A", "#D97706", "🧃"),
        "batches": [(22, 45, 13000)],
    },
    {
        "slug": "gazsiz-suv-1-5l",
        "category": "ichimliklar",
        "name_uz": "Tog' mineral suvi 1.5L",
        "name_ru": "Горная минеральная вода 1.5 л",
        "desc_uz": "Toza buloq suvi, gazsiz, kundalik tetiklik uchun.",
        "desc_ru": "Чистая негазированная родниковая вода на каждый день.",
        "unit": "dona",
        "price": 5000,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 0, "protein": 0.0, "fat": 0.0, "carbs": 0.0},
        "theme": ("#ECFEFF", "#DBEAFE", "#0284C7", "💧"),
        "batches": [(60, 120, 2900)],
    },
    {
        "slug": "kok-choy-navoiy-100g",
        "category": "ichimliklar",
        "name_uz": "Ko'k choy №95 (100g)",
        "name_ru": "Зелёный чай №95 (100 г)",
        "desc_uz": "Xushbo'y va tinchlantiruvchi an'anaviy o'zbek ko'k choyi.",
        "desc_ru": "Ароматный классический узбекский зелёный чай.",
        "unit": "dona",
        "price": 14000,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": False,
        "nutrition": {"calories": 1, "protein": 0.0, "fat": 0.0, "carbs": 0.2},
        "theme": ("#ECFDF5", "#D1FAE5", "#047857", "🍵"),
        "batches": [(16, 180, 9500)],
    },
    {
        "slug": "devzira-guruch-1kg",
        "category": "baqqollik",
        "name_uz": "Devzira guruch (1 kg)",
        "name_ru": "Рис Девзира (1 кг)",
        "desc_uz": "Haqiqiy Farg'ona oshi uchun saralangan devzira guruch.",
        "desc_ru": "Отборный рис Девзира для настоящего ферганского плова.",
        "unit": "kg",
        "price": 32000,
        "old_price": 38000,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 350, "protein": 7.0, "fat": 0.6, "carbs": 78.0},
        "theme": ("#FEFCE8", "#FFEDD5", "#B45309", "🍚"),
        "batches": [(30, 180, 24000)],
    },
    {
        "slug": "kungaboqar-yogi-1l",
        "category": "baqqollik",
        "name_uz": "Kungaboqar yog'i (1L)",
        "name_ru": "Подсолнечное масло (1 л)",
        "desc_uz": "Tozalangan, hidsiz sifatli o'simlik yog'i.",
        "desc_ru": "Рафинированное дезодорированное подсолнечное масло.",
        "unit": "dona",
        "price": 21500,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 884, "protein": 0.0, "fat": 100.0, "carbs": 0.0},
        "theme": ("#FEFCE8", "#FEF9C3", "#A16207", "🫗"),
        "batches": [(24, 150, 16500)],
    },
    {
        "slug": "tog-asali-500g",
        "category": "shirinliklar",
        "name_uz": "Tog' asali (tabiiy, 500g)",
        "name_ru": "Горный мёд (натуральный, 500 г)",
        "desc_uz": "Shakar qo'shilmagan, shifobaxsh tog' gullari asali.",
        "desc_ru": "Натуральный цветочный горный мёд без добавок.",
        "unit": "dona",
        "price": 55000,
        "old_price": 68000,
        "is_flash_sale": True,
        "is_popular": True,
        "nutrition": {"calories": 304, "protein": 0.3, "fat": 0.0, "carbs": 82.0},
        "theme": ("#FFFBEB", "#FDE68A", "#B45309", "🍯"),
        "batches": [(9, 300, 41000)],
    },
    {
        "slug": "qora-shokolad-100g",
        "category": "shirinliklar",
        "name_uz": "Qora shokolad 70% (100g)",
        "name_ru": "Тёмный шоколад 70% (100 г)",
        "desc_uz": "Sifatli kakao donlaridan tayyorlangan klassik qora shokolad.",
        "desc_ru": "Классический тёмный шоколад из отборных какао-бобов.",
        "unit": "dona",
        "price": 18500,
        "old_price": 22000,
        "is_flash_sale": False,
        "is_popular": False,
        "nutrition": {"calories": 546, "protein": 6.1, "fat": 31.0, "carbs": 52.0},
        "theme": ("#F5F5F4", "#E7E5E4", "#57534E", "🍫"),
        "batches": [(3, 90, 13000)],  # low stock
    },
    {
        "slug": "halva-kunzhut-350g",
        "category": "shirinliklar",
        "name_uz": "Kunjutli xolva 350g",
        "name_ru": "Кунжутная халва 350 г",
        "desc_uz": "Og'izda eruvchi, yong'oqli va kunjutli sharq shirinligi.",
        "desc_ru": "Нежная восточная халва из кунжута с ореховыми нотками.",
        "unit": "dona",
        "price": 24000,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": False,
        "nutrition": {"calories": 516, "protein": 11.6, "fat": 29.7, "carbs": 50.6},
        "theme": ("#FFFBEB", "#FFEDD5", "#9A3412", "🍬"),
        "batches": [(12, 60, 17000)],
    },
    {
        "slug": "tuxum-oq-10-dona",
        "category": "sut-mahsulotlari",
        "name_uz": "Tuxum oq (10 dona)",
        "name_ru": "Яйца белые (10 шт)",
        "desc_uz": "Yangi fermadan oq tuxumlar, nonushta va pishiriqlar uchun. Har biri sinchkovlik bilan saralangan.",
        "desc_ru": "Свежие белые яйца с фермы для завтраков и выпечки. Каждое тщательно отобрано.",
        "unit": "dona",
        "price": 18000,
        "old_price": None,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 155, "protein": 13.0, "fat": 11.0, "carbs": 1.1},
        "theme": ("#FFFBEB", "#FEF3C7", "#B45309", "🥚"),
        "batches": [(24, 6, 13000)],
    },
    {
        "slug": "lazer-guruch-1kg",
        "category": "baqqollik",
        "name_uz": "Lazer guruch (1 kg)",
        "name_ru": "Рис Лазер (1 кг)",
        "desc_uz": "Osh uchun maxsus Lazer navli guruch. Donasi uzun, pishganda sochilma-sochil bo'ladi.",
        "desc_ru": "Рис сорта Лазер для плова. Длинное зерно, при варке остаётся рассыпчатым.",
        "unit": "kg",
        "price": 22000,
        "old_price": 26000,
        "is_flash_sale": False,
        "is_popular": True,
        "nutrition": {"calories": 360, "protein": 7.0, "fat": 0.6, "carbs": 79.0},
        "theme": ("#F0FDF4", "#ECFDF5", "#15803D", "🍚"),
        "batches": [(30, 180, 16000)],
    },
]

def _render_banner_svg(label: str, headline: str, accent: str, secondary: str, badge: str, emoji: str, dark: bool = False) -> str:
    safe_label = escape(label[:28])
    safe_headline = escape(headline[:36])
    safe_badge = escape(badge[:18])
    bg_a = "#0F172A" if dark else "#FFFFFF"
    bg_b = "#1E293B" if dark else accent
    fg = "#FFFFFF" if dark else "#0F172A"
    sub_fg = "#CBD5E1" if dark else "#334155"
    card_bg = "rgba(255,255,255,0.10)" if dark else "rgba(255,255,255,0.82)"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 420" width="720" height="420">
  <defs>
    <linearGradient id="bbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg_a}"/>
      <stop offset="100%" stop-color="{bg_b}"/>
    </linearGradient>
    <radialGradient id="bglow" cx="72%" cy="48%" r="46%">
      <stop offset="0%" stop-color="{secondary}" stop-opacity="0.35"/>
      <stop offset="100%" stop-color="{secondary}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="720" height="420" rx="32" fill="url(#bbg)"/>
  <circle cx="560" cy="200" r="220" fill="url(#bglow)"/>
  <circle cx="620" cy="90" r="85" fill="{secondary}" fill-opacity="0.16"/>
  <circle cx="110" cy="360" r="95" fill="{secondary}" fill-opacity="0.12"/>
  <rect x="44" y="42" width="186" height="40" rx="20" fill="{secondary}"/>
  <text x="137" y="68" font-size="16" font-weight="800" fill="#FFFFFF" text-anchor="middle" font-family="Inter, system-ui, sans-serif">{safe_badge}</text>
  <rect x="44" y="256" width="380" height="114" rx="24" fill="{card_bg}"/>
  <text x="72" y="305" font-size="28" font-weight="800" fill="{fg}" font-family="Inter, system-ui, sans-serif">{safe_headline}</text>
  <text x="72" y="341" font-size="19" font-weight="600" fill="{sub_fg}" font-family="Inter, system-ui, sans-serif">{safe_label}</text>
  <circle cx="556" cy="212" r="118" fill="{card_bg}" stroke="{secondary}" stroke-opacity="0.35" stroke-width="4"/>
  <text x="556" y="246" font-size="122" text-anchor="middle" font-family="Segoe UI Emoji, Apple Color Emoji, Noto Color Emoji, sans-serif">{emoji}</text>
</svg>
"""


BANNERS_DATA = [
    {
        "title_uz": "Click & Collect: 20 daqiqada tayyor",
        "title_ru": "Click & Collect: готово за 20 минут",
        "subtitle_uz": "Shahre Korddagi Yelkadosh Marketdan onlayn band qiling va navbatsiz QR kod bilan olib keting.",
        "subtitle_ru": "Бронируйте свежие продукты онлайн и забирайте готовый заказ по QR-коду без очереди.",
        "cta_text_uz": "Katalogga o'tish",
        "cta_text_ru": "Перейти в каталог",
        "cta_url": "/catalog",
        "bg_color": "#ECFDF5",
        "sort_order": 1,
        "slug": "click-collect-20min",
        "svg": ("Navbatsiz olib keting", "20 daq tayyor", "#D1FAE5", "#16A34A", "CLICK & COLLECT", "🛍️", False),
    },
    {
        "title_uz": "Haftalik -30% Tezkor sotuv",
        "title_ru": "Еженедельная распродажа -30%",
        "subtitle_uz": "Yangi va sara mahsulotlarga maksimal chegirma. YELKA10 promokodi bilan qo'shimcha -10%!",
        "subtitle_ru": "Максимальные скидки на свежие продукты. Промокод YELKA10 даёт ещё -10%!",
        "cta_text_uz": "Tezkor sotuvga o'tish",
        "cta_text_ru": "Смотреть скидки",
        "cta_url": "/catalog?is_flash_sale=true",
        "bg_color": "#FEF3C7",
        "sort_order": 2,
        "slug": "haftalik-tezkor-sotuv",
        "svg": ("YELKA10 bilan yana -10%", "Haftalik -30%", "#FDE68A", "#D97706", "TEZKOR SOTUV", "🔥", False),
    },
    {
        "title_uz": "Har bir xariddan 3% keshbek",
        "title_ru": "3% кешбэк с каждой покупки",
        "subtitle_uz": "Bonuslarni yig'ing va keyingi xaridlarda to'lov sifatida ishlating. Oddiy va shaffof.",
        "subtitle_ru": "Копите бонусы и оплачивайте ими следующие заказы. Просто и прозрачно.",
        "cta_text_uz": "Aksiyalarni ko'rish",
        "cta_text_ru": "Смотреть акции",
        "cta_url": "/promos",
        "bg_color": "#0F172A",
        "sort_order": 3,
        "slug": "keshbek-3-foiz",
        "svg": ("Keyingi xaridlarda ishlating", "3% Keshbek VIP", "#1E293B", "#16A34A", "BONUS DASTURI", "🎁", True),
    },
]


BUNDLES_DATA = [
    {
        "title_uz": "Nonushta to'plami",
        "title_ru": "Набор «Завтрак»",
        "desc_uz": "Bir stakan sut, 10 ta tuxum va 2 ta issiq non — oilaviy nonushta uchun tayyor yechim.",
        "desc_ru": "Молоко, 10 яиц и 2 лепёшки — готовое решение для семейного завтрака.",
        "bundle_price": 37000,
        "sort_order": 1,
        "slug": "nonushta-toplami",
        "theme": ("#EFF6FF", "#ECFDF5", "#1D4ED8", "🧺"),
        "items": [
            {"slug": "musaffo-sut-1l", "quantity": 1},
            {"slug": "tuxum-oq-10-dona", "quantity": 1},
            {"slug": "samarqand-non-issiq", "quantity": 2},
        ],
    },
    {
        "title_uz": "Osh to'plami",
        "title_ru": "Набор «Плов»",
        "desc_uz": "2 kg Lazer guruch, 1 L yog' va 1 kg pomidor — mazali osh uchun asosiy mahsulotlar.",
        "desc_ru": "2 кг риса Лазер, 1 л масла и 1 кг помидоров — основа для вкусного плова.",
        "bundle_price": 75000,
        "sort_order": 2,
        "slug": "osh-toplami",
        "theme": ("#FFFBEB", "#FEF3C7", "#D97706", "🍲"),
        "items": [
            {"slug": "lazer-guruch-1kg", "quantity": 2},
            {"slug": "kungaboqar-yogi-1l", "quantity": 1},
            {"slug": "toshkent-pomidor-qizil", "quantity": 1},
        ],
    },
]


SLOTS_DATA = [
    {"code": "express", "label_uz": "Tezkor 20–30 daq", "label_ru": "Экспресс 20–30 мин", "start": time(8, 0), "end": time(23, 0), "max_orders": 25, "is_express": True},
    {"code": "slot_16_17", "label_uz": "16:00–17:00", "label_ru": "16:00–17:00", "start": time(16, 0), "end": time(17, 0), "max_orders": 20, "is_express": False},
    {"code": "slot_17_18", "label_uz": "17:00–18:00", "label_ru": "17:00–18:00", "start": time(17, 0), "end": time(18, 0), "max_orders": 20, "is_express": False},
    {"code": "slot_18_19", "label_uz": "18:00–19:00", "label_ru": "18:00–19:00", "start": time(18, 0), "end": time(19, 0), "max_orders": 20, "is_express": False},
]


class Command(BaseCommand):
    help = "Idempotently seed Yelkadosh Market demo catalog, accounts, slots, promos, and sample orders."

    def handle(self, *args, **options):
        today = timezone.localdate()
        svg_dir = Path(settings.BASE_DIR) / "static" / "catalog" / "products"
        svg_dir.mkdir(parents=True, exist_ok=True)

        with transaction.atomic():
            # 1. Categories
            categories_by_slug = {}
            for cat in CATEGORIES_DATA:
                obj, _ = Category.objects.update_or_create(
                    slug=cat["slug"],
                    defaults={
                        "name_uz": cat["name_uz"],
                        "name_ru": cat["name_ru"],
                        "icon": cat["icon"],
                        "sort_order": cat["sort_order"],
                        "is_active": True,
                    },
                )
                categories_by_slug[cat["slug"]] = obj

            # 2. Products + SVG assets + StockBatches
            products_by_slug = {}
            for idx, pdata in enumerate(PRODUCTS_DATA, start=1):
                bg_start, bg_end, accent, emoji = pdata["theme"]
                svg_path = svg_dir / f"{pdata['slug']}.svg"
                if not svg_path.exists():
                    svg_path.write_text(
                        _render_product_svg(
                            pdata["name_uz"],
                            f"{pdata['price']:,}".replace(",", " ") + f" so'm / {pdata['unit']}",
                            bg_start,
                            bg_end,
                            accent,
                            emoji,
                        ),
                        encoding="utf-8",
                    )
                image_url = f"/static/catalog/products/{pdata['slug']}.svg"
                default_barcode = f"4780000{idx:05d}1"
                default_sku = f"YM-{idx:04d}"
                default_cost = int(pdata["batches"][0][2]) if pdata.get("batches") else int(pdata["price"] * 0.72)
                product, created = Product.objects.get_or_create(
                    slug=pdata["slug"],
                    defaults={
                        "category": categories_by_slug[pdata["category"]],
                        "name_uz": pdata["name_uz"],
                        "name_ru": pdata["name_ru"],
                        "desc_uz": pdata["desc_uz"],
                        "desc_ru": pdata["desc_ru"],
                        "unit": pdata["unit"],
                        "price": pdata["price"],
                        "old_price": pdata["old_price"],
                        "cost_price": default_cost,
                        "barcode": default_barcode,
                        "sku": default_sku,
                        "is_flash_sale": pdata["is_flash_sale"],
                        "is_popular": pdata["is_popular"],
                        "image_url": image_url,
                        "gallery_urls": [image_url],
                        "nutrition": pdata["nutrition"],
                        "is_active": True,
                    },
                )
                if not created:
                    dirty_fields = []
                    if not product.barcode:
                        product.barcode = default_barcode
                        dirty_fields.append("barcode")
                    if not product.sku:
                        product.sku = default_sku
                        dirty_fields.append("sku")
                    if product.cost_price == 0 and default_cost > 0:
                        product.cost_price = default_cost
                        dirty_fields.append("cost_price")
                    if dirty_fields:
                        product.save(update_fields=dirty_fields + ["updated_at"])
                products_by_slug[pdata["slug"]] = product

                if created or not product.batches.exists():
                    for qty, days_offset, cost in pdata["batches"]:
                        StockBatch.objects.create(
                            product=product,
                            quantity=qty,
                            expiry_date=today + timedelta(days=days_offset),
                            cost_price=cost,
                        )

            # 2b. Demo suppliers (idempotent)
            for sdata in (
                {
                    "name": "Baraka Agro MChJ",
                    "phone": "+998901001122",
                    "contact_person": "Rustam Valiyev",
                    "address": "Toshkent, Chorsu ulgurji bozori",
                },
                {
                    "name": "Musaffo Sut Distribution",
                    "phone": "+998901003344",
                    "contact_person": "Dilshod Tursunov",
                    "address": "Toshkent, Sergeli tumani",
                },
            ):
                Supplier.objects.get_or_create(name=sdata["name"], defaults=sdata)

            # 2c. Default Hero Banners (idempotent)
            banner_svg_dir = Path(settings.BASE_DIR) / "static" / "catalog" / "banners"
            banner_svg_dir.mkdir(parents=True, exist_ok=True)
            for bdata in BANNERS_DATA:
                svg_path = banner_svg_dir / f"{bdata['slug']}.svg"
                if not svg_path.exists():
                    label, headline, accent, secondary, badge, emoji, dark = bdata["svg"]
                    svg_path.write_text(
                        _render_banner_svg(label, headline, accent, secondary, badge, emoji, dark=dark),
                        encoding="utf-8",
                    )
                img_url = f"/static/catalog/banners/{bdata['slug']}.svg"
                Banner.objects.get_or_create(
                    title_uz=bdata["title_uz"],
                    defaults={
                        "title_ru": bdata["title_ru"],
                        "subtitle_uz": bdata["subtitle_uz"],
                        "subtitle_ru": bdata["subtitle_ru"],
                        "cta_text_uz": bdata["cta_text_uz"],
                        "cta_text_ru": bdata["cta_text_ru"],
                        "cta_url": bdata["cta_url"],
                        "desktop_image": img_url,
                        "mobile_image": img_url,
                        "bg_color": bdata["bg_color"],
                        "sort_order": bdata["sort_order"],
                        "is_active": True,
                    },
                )

            # 2d. Ready-made combos (Tayyor to'plamlar, idempotent)
            bundle_svg_dir = Path(settings.BASE_DIR) / "static" / "catalog" / "bundles"
            bundle_svg_dir.mkdir(parents=True, exist_ok=True)
            for bdata in BUNDLES_DATA:
                svg_path = bundle_svg_dir / f"{bdata['slug']}.svg"
                if not svg_path.exists():
                    bg_start, bg_end, accent, emoji = bdata["theme"]
                    svg_path.write_text(
                        _render_product_svg(
                            bdata["title_uz"],
                            f"{bdata['bundle_price']:,}".replace(",", " ") + " so'm / to'plam",
                            bg_start,
                            bg_end,
                            accent,
                            emoji,
                        ),
                        encoding="utf-8",
                    )
                img_url = f"/static/catalog/bundles/{bdata['slug']}.svg"
                bundle, _ = Bundle.objects.get_or_create(
                    title_uz=bdata["title_uz"],
                    defaults={
                        "title_ru": bdata["title_ru"],
                        "desc_uz": bdata["desc_uz"],
                        "desc_ru": bdata["desc_ru"],
                        "image": img_url,
                        "bundle_price": bdata["bundle_price"],
                        "sort_order": bdata["sort_order"],
                        "is_active": True,
                    },
                )
                for item in bdata["items"]:
                    product = products_by_slug.get(item["slug"])
                    if product is None:
                        continue
                    BundleItem.objects.get_or_create(
                        bundle=bundle,
                        product=product,
                        defaults={"quantity": item["quantity"]},
                    )

            # 3. Pickup Slots
            slots_by_code = {}
            for sdata in SLOTS_DATA:
                slot, _ = PickupSlot.objects.update_or_create(
                    code=sdata["code"],
                    defaults={
                        "label_uz": sdata["label_uz"],
                        "label_ru": sdata["label_ru"],
                        "start_time": sdata["start"],
                        "end_time": sdata["end"],
                        "max_orders": sdata["max_orders"],
                        "is_express": sdata["is_express"],
                        "is_active": True,
                    },
                )
                slots_by_code[sdata["code"]] = slot

            # 4. PromoCode
            PromoCode.objects.update_or_create(
                code="YELKA10",
                defaults={
                    "discount_percent": 10,
                    "min_subtotal": 0,
                    "max_discount": None,
                    "is_active": True,
                    "valid_until": timezone.now() + timedelta(days=365),
                },
            )

            # 5. Demo accounts
            owner, owner_created = User.objects.get_or_create(
                phone="+998901112233",
                defaults={
                    "full_name": "Komiljon Roziyev",
                    "role": User.Role.OWNER,
                    "language": "uz",
                    "is_verified": True,
                    "is_active": True,
                    "is_staff": True,
                    "is_superuser": True,
                    "auth_provider": User.AuthProvider.LOCAL,
                },
            )
            if owner_created:
                owner.set_password("Owner123!")
                owner.save(update_fields=["password"])

            staff, staff_created = User.objects.get_or_create(
                phone="+998902223344",
                defaults={
                    "full_name": "Aziza Karimova",
                    "role": User.Role.STAFF,
                    "language": "uz",
                    "is_verified": True,
                    "is_active": True,
                    "is_staff": True,
                    "auth_provider": User.AuthProvider.LOCAL,
                },
            )
            if staff_created:
                staff.set_password("Staff123!")
                staff.save(update_fields=["password"])

            customer, cust_created = User.objects.get_or_create(
                phone="+998903334455",
                defaults={
                    "full_name": "Jasur Toshmatov",
                    "role": User.Role.CUSTOMER,
                    "language": "uz",
                    "is_verified": True,
                    "is_active": True,
                    "auth_provider": User.AuthProvider.LOCAL,
                },
            )
            if cust_created:
                customer.set_password("Customer123!")
                customer.save(update_fields=["password"])

            # Initial 15,000 so'm cashback ledger balance for demo customer (strictly idempotent)
            if get_cashback_balance(customer) == 0 and not CashbackTransaction.objects.filter(user=customer).exists():
                record_cashback_transaction(
                    user=customer,
                    tx_type=CashbackTransaction.TxType.ADJUSTMENT,
                    amount=15000,
                    note="Xush kelibsiz keshbek bonusi",
                )

            # 6. Sample Orders (active + 7-day sales history)
            now = timezone.now()
            sample_orders = [
                # Active pipeline today
                {
                    "code": "#YM-101",
                    "status": Order.Status.RECEIVED,
                    "payment_status": Order.PaymentStatus.PENDING,
                    "customer_name": "Jasur Toshmatov",
                    "customer_phone": "+998903334455",
                    "user": customer,
                    "slot": "express",
                    "days_ago": 0,
                    "items": [("toshkent-pomidor-qizil", 2), ("musaffo-sut-1l", 2), ("samarqand-non-issiq", 3)],
                },
                {
                    "code": "#YM-102",
                    "status": Order.Status.PREPARING,
                    "payment_status": Order.PaymentStatus.PENDING,
                    "customer_name": "Dilnoza Rahimova",
                    "customer_phone": "+998904445566",
                    "user": None,
                    "slot": "slot_16_17",
                    "days_ago": 0,
                    "items": [("mol-goshti-lahm-1kg", 1), ("devzira-guruch-1kg", 2), ("kungaboqar-yogi-1l", 1)],
                },
                {
                    "code": "#YM-103",
                    "status": Order.Status.READY,
                    "payment_status": Order.PaymentStatus.PENDING,
                    "customer_name": "Bobur Alimov",
                    "customer_phone": "+998905556677",
                    "user": None,
                    "slot": "slot_17_18",
                    "days_ago": 0,
                    "items": [("tog-asali-500g", 1), ("kok-choy-navoiy-100g", 2), ("qora-shokolad-100g", 1)],
                },
                {
                    "code": "#YM-104",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Jasur Toshmatov",
                    "customer_phone": "+998903334455",
                    "user": customer,
                    "slot": "slot_18_19",
                    "days_ago": 0,
                    "items": [("apelsin-sharbat-1l", 3), ("olma-fudji-saralangan", 2), ("kruassan-shokoladli", 2)],
                },
                # 7-day sales spread
                {
                    "code": "#YM-105",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Malika Saidova",
                    "customer_phone": "+998906667788",
                    "user": None,
                    "slot": "express",
                    "days_ago": 1,
                    "items": [("mol-goshti-lahm-1kg", 2), ("devzira-guruch-1kg", 2), ("gazsiz-suv-1-5l", 4)],
                },
                {
                    "code": "#YM-106",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Sardor Qodirov",
                    "customer_phone": "+998907778899",
                    "user": None,
                    "slot": "slot_16_17",
                    "days_ago": 2,
                    "items": [("tog-asali-500g", 2), ("qaymoq-fermer-300g", 3), ("samarqand-non-issiq", 5)],
                },
                {
                    "code": "#YM-107",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Nigora Karimova",
                    "customer_phone": "+998908889900",
                    "user": None,
                    "slot": "slot_17_18",
                    "days_ago": 3,
                    "items": [("banan-ekvador-1kg", 3), ("olma-fudji-saralangan", 3), ("apelsin-sharbat-1l", 2)],
                },
                {
                    "code": "#YM-108",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Otabek Mirzayev",
                    "customer_phone": "+998901234567",
                    "user": None,
                    "slot": "express",
                    "days_ago": 4,
                    "items": [("mol-goshti-lahm-1kg", 1), ("kungaboqar-yogi-1l", 2), ("qatiq-tabiiy-900ml", 3)],
                },
                {
                    "code": "#YM-109",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Zilola Xasanova",
                    "customer_phone": "+998902345678",
                    "user": None,
                    "slot": "slot_18_19",
                    "days_ago": 5,
                    "items": [("halva-kunzhut-350g", 3), ("kok-choy-navoiy-100g", 3), ("qora-shokolad-100g", 2)],
                },
                {
                    "code": "#YM-110",
                    "status": Order.Status.COMPLETED,
                    "payment_status": Order.PaymentStatus.PAID,
                    "customer_name": "Umidjon Ergashev",
                    "customer_phone": "+998903456789",
                    "user": None,
                    "slot": "express",
                    "days_ago": 6,
                    "items": [("devzira-guruch-1kg", 3), ("mol-goshti-lahm-1kg", 1), ("toshkent-pomidor-qizil", 4)],
                },
            ]

            for odata in sample_orders:
                if Order.objects.filter(code=odata["code"]).exists():
                    continue
                subtotal = 0
                line_rows = []
                for slug, qty in odata["items"]:
                    prod = products_by_slug[slug]
                    line_total = prod.price * qty
                    subtotal += line_total
                    line_rows.append((prod, qty, line_total))

                created_at = now - timedelta(days=odata["days_ago"], hours=1)
                order = Order.objects.create(
                    code=odata["code"],
                    user=odata["user"],
                    customer_name=odata["customer_name"],
                    customer_phone=odata["customer_phone"],
                    pickup_slot=slots_by_code[odata["slot"]],
                    status=odata["status"],
                    payment_method=Order.PaymentMethod.PICKUP,
                    payment_status=odata["payment_status"],
                    subtotal=subtotal,
                    total=subtotal,
                    cashback_earned=int(subtotal * 0.03) if (odata["user"] and odata["status"] == Order.Status.COMPLETED) else 0,
                    created_at=created_at,
                )
                for prod, qty, line_total in line_rows:
                    OrderItem.objects.create(
                        order=order,
                        product=prod,
                        product_name_uz=prod.name_uz,
                        product_name_ru=prod.name_ru,
                        unit=prod.unit,
                        image_url=prod.image_url,
                        unit_price=prod.price,
                        quantity=qty,
                        line_total=line_total,
                    )

            # Ensure sequence starts after seeded orders
            seq, _ = OrderSequence.objects.get_or_create(name="order", defaults={"last_number": 110})
            if seq.last_number < 110:
                seq.last_number = 110
                seq.save(update_fields=["last_number"])

            # Seed one initial AuditLog entry so audit table isn't empty
            if not AuditLog.objects.exists():
                AuditLog.objects.create(
                    actor=owner,
                    actor_name=owner.full_name,
                    actor_phone=owner.phone,
                    action="initial_seed",
                    entity_type="system",
                    entity_id="yelkadosh-market",
                    old_value=None,
                    new_value={"categories": len(CATEGORIES_DATA), "products": len(PRODUCTS_DATA)},
                    reason="Boshlang'ich demo katalog ma'lumotlari yuklandi",
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {Category.objects.count()} categories, "
                f"{Product.objects.count()} products, "
                f"{Banner.objects.count()} banners, "
                f"{Bundle.objects.count()} bundles, "
                f"{StockBatch.objects.count()} stock batches, "
                f"{PickupSlot.objects.count()} slots, "
                f"{Order.objects.count()} orders, "
                f"{User.objects.count()} users."
            )
        )
