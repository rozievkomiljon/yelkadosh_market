from contextvars import ContextVar

_current_lang: ContextVar[str] = ContextVar("yelkadosh_lang", default="uz")


def parse_accept_language(header: str | None) -> str:
    if not header:
        return "uz"
    lowered = header.lower()
    ru_idx = lowered.find("ru")
    uz_idx = lowered.find("uz")
    if ru_idx != -1 and (uz_idx == -1 or ru_idx < uz_idx):
        return "ru"
    return "uz"


def set_current_language(lang: str) -> None:
    _current_lang.set("ru" if lang == "ru" else "uz")


def get_current_language() -> str:
    return _current_lang.get()


def tr(uz: str, ru: str, lang: str | None = None) -> str:
    active = lang or get_current_language()
    return ru if active == "ru" else uz
