from .i18n import parse_accept_language, set_current_language


class LanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        lang = parse_accept_language(request.headers.get("Accept-Language"))
        request.lang = lang
        set_current_language(lang)
        response = self.get_response(request)
        response["Content-Language"] = lang
        return response
