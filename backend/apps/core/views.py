from django.conf import settings
from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        db_status = "ok"
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            db_status = "error"

        redis_status = "skipped"
        redis_url = getattr(settings, "REDIS_URL", "")
        if redis_url:
            try:
                import redis

                client = redis.from_url(redis_url, socket_connect_timeout=1, socket_timeout=1)
                client.ping()
                redis_status = "ok"
            except Exception:
                redis_status = "error"

        overall = "ok" if db_status == "ok" else "error"
        http_status = 200 if overall == "ok" else 503
        return Response(
            {"status": overall, "db": db_status, "redis": redis_status},
            status=http_status,
        )
