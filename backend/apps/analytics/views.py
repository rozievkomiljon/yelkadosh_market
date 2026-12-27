from django.http import HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsOwner, IsStaffOrOwner

from .services import (
    export_finance_pnl_csv,
    export_finance_pnl_xlsx,
    get_alerts_data,
    get_dashboard_data,
    get_dead_stock,
    get_finance_pnl,
)


class AdminDashboardView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        return Response(get_dashboard_data())


class AdminAlertsView(APIView):
    permission_classes = [IsStaffOrOwner]

    def get(self, request):
        return Response(get_alerts_data())


class AdminFinancePnlView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        pnl = get_finance_pnl(
            range_key=request.query_params.get("range", "today"),
            start_str=request.query_params.get("start"),
            end_str=request.query_params.get("end"),
        )
        return Response(pnl)


class AdminDeadStockView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        raw_days = (request.query_params.get("days") or "").strip()
        days = int(raw_days) if raw_days.isdigit() else None
        items = get_dead_stock(days=days)
        return Response({"count": len(items), "results": items})


class AdminFinanceExportView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        pnl = get_finance_pnl(
            range_key=request.query_params.get("range", "30d"),
            start_str=request.query_params.get("start"),
            end_str=request.query_params.get("end"),
        )
        fmt = (request.query_params.get("fmt") or request.query_params.get("file_format") or "csv").strip().lower()
        fname = f"yelkadosh-pnl-{pnl['start_date']}-{pnl['end_date']}"
        if fmt == "xlsx":
            content = export_finance_pnl_xlsx(pnl)
            resp = HttpResponse(
                content,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            resp["Content-Disposition"] = f'attachment; filename="{fname}.xlsx"'
            return resp
        content = export_finance_pnl_csv(pnl)
        resp = HttpResponse(content, content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{fname}.csv"'
        return resp
