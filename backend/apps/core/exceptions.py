from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .i18n import tr


class ConflictError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "Konflikt yuz berdi."


class LocalizedBadRequest(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "bad_request"
    default_detail = "Noto'g'ri so'rov."


class LocalizedForbidden(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "forbidden"
    default_detail = "Ruxsat berilmagan."


class LocalizedNotFound(APIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_code = "not_found"
    default_detail = "Topilmadi."


def localized_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return Response(
            {"detail": tr("Serverda kutilmagan xatolik yuz berdi.", "Произошла внутренняя ошибка сервера.")},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(response.data, dict):
        if "detail" in response.data:
            code = getattr(exc, "default_code", None)
            if response.status_code == status.HTTP_401_UNAUTHORIZED and code == "not_authenticated":
                response.data["detail"] = tr(
                    "Avtorizatsiya talab qilinadi.",
                    "Требуется авторизация.",
                )
            elif response.status_code == status.HTTP_403_FORBIDDEN and code == "permission_denied":
                response.data["detail"] = tr(
                    "Bu amal uchun ruxsatingiz yo'q.",
                    "У вас нет прав для выполнения этого действия.",
                )
            elif response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                response.data["detail"] = tr(
                    "Juda ko'p so'rov yuborildi. Birozdan so'ng qayta urinib ko'ring.",
                    "Слишком много запросов. Пожалуйста, попробуйте позже.",
                )
    return response
