from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import PromoValidateSerializer
from .services import evaluate_promo_code


class PromoValidateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "promo_validate"

    def post(self, request):
        serializer = PromoValidateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = evaluate_promo_code(
            code=serializer.validated_data["code"],
            subtotal=serializer.validated_data["subtotal"],
        )
        return Response(result)
