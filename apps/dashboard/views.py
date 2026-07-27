from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.branches.models import Branch
from apps.common.permissions import IsSuperAdmin
from apps.parcels.models import Parcel
from apps.roles.models import Role

User = get_user_model()


class SuperAdminDashboardView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(
        tags=["Dashboard"],
        summary="SuperAdmin dashboard statistics",
        description="Aggregate parcel, revenue, branch, and user metrics for the SuperAdmin console.",
    )
    def get(self, request):
        today = timezone.localdate()
        parcels = Parcel.objects.filter(is_deleted=False)

        today_parcels = parcels.filter(created_at__date=today).count()
        pending = parcels.filter(
            status__in=[
                Parcel.Status.PENDING,
                Parcel.Status.ASSIGNED,
                Parcel.Status.IN_TRANSIT,
                Parcel.Status.OUT_FOR_DELIVERY,
            ]
        ).count()
        delivered = parcels.filter(status=Parcel.Status.DELIVERED).count()
        failed = parcels.filter(status=Parcel.Status.FAILED).count()

        revenue = parcels.aggregate(total=Sum("delivery_charge"))["total"] or Decimal("0")
        cod_collection = (
            parcels.filter(status=Parcel.Status.DELIVERED).aggregate(total=Sum("cod_amount"))[
                "total"
            ]
            or Decimal("0")
        )

        branch_performance = list(
            parcels.values("branch_id", "branch__name")
            .annotate(
                total=Count("id"),
                delivered=Count("id", filter=Q(status=Parcel.Status.DELIVERED)),
            )
            .order_by("-total")[:10]
        )

        monthly = list(
            parcels.annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(
                parcels=Count("id"),
                revenue=Sum("delivery_charge"),
            )
            .order_by("month")[:12]
        )

        users = User.objects.filter(role__isnull=False)
        stats = {
            "parcels": {
                "total": parcels.count(),
                "today": today_parcels,
                "pending_deliveries": pending,
                "delivered": delivered,
                "failed": failed,
            },
            "finance": {
                "total_revenue": str(revenue),
                "cod_collection": str(cod_collection),
            },
            "users": {
                "managers": users.filter(role__code=Role.Code.MANAGER).count(),
                "deliverymen": users.filter(role__code=Role.Code.DELIVERY_MAN).count(),
                "customers": users.filter(role__code=Role.Code.CUSTOMER).count(),
            },
            "branches": {
                "total": Branch.objects.count(),
                "active": Branch.objects.filter(status=Branch.Status.ACTIVE).count(),
            },
            "branch_performance": [
                {
                    "branch_id": row["branch_id"],
                    "branch_name": row["branch__name"] or "Unassigned",
                    "total": row["total"],
                    "delivered": row["delivered"],
                }
                for row in branch_performance
            ],
            "monthly_reports": [
                {
                    "month": row["month"].date().isoformat() if row["month"] else None,
                    "parcels": row["parcels"],
                    "revenue": str(row["revenue"] or 0),
                }
                for row in monthly
            ],
        }
        return Response({"success": True, "data": stats, "error": None})
