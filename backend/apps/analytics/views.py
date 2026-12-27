from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsOwner, IsStaffOrOwner

from .services import get_alerts_data, get_dashboard_data


class AdminDashboardView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        return Response(get_dashboard_data())


class AdminAlertsView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        return Response(get_alerts_data())
