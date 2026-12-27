from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsOwner

from .models import AuditLog
from .serializers import AuditLogSerializer


class AdminAuditLogListView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        qs = AuditLog.objects.all()
        action = (request.query_params.get("action") or "").strip()
        if action:
            qs = qs.filter(action=action)
        entity_type = (request.query_params.get("entity_type") or "").strip()
        if entity_type:
            qs = qs.filter(entity_type=entity_type)
        try:
            limit = min(max(int(request.query_params.get("limit", 100) or 100), 1), 500)
        except ValueError:
            limit = 100
        total = qs.count()
        items = qs[:limit]
        return Response({"count": total, "results": AuditLogSerializer(items, many=True).data})
