import re


def format_uzs(amount: int | float) -> str:
    rounded = int(round(amount))
    return f"{rounded:,}".replace(",", " ") + " so'm"


def normalize_phone(raw: str) -> str:
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 9:
        digits = "998" + digits
    elif len(digits) == 10 and digits.startswith("0"):
        digits = "998" + digits[1:]
    if digits:
        return f"+{digits}"
    return str(raw).strip()


def normalize_order_code(raw: str) -> str:
    cleaned = (raw or "").strip().upper()
    if cleaned.startswith("%23"):
        cleaned = "#" + cleaned[3:]
    if cleaned and not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    return cleaned
