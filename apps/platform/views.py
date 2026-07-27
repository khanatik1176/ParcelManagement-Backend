from csv import writer as csv_writer
from datetime import datetime
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsSuperAdmin
from apps.parcels.models import Parcel
from apps.platform.models import (
    AuditLog,
    BackupJob,
    NotificationTemplate,
    Permission,
    PricingRule,
    Refund,
    RolePermission,
    Settlement,
    SystemSettings,
    WalletLedger,
)
from apps.platform.serializers import (
    AuditLogSerializer,
    BackupJobSerializer,
    NotificationTemplateSerializer,
    PermissionSerializer,
    PricingRuleSerializer,
    QuoteSerializer,
    RefundSerializer,
    RoleAdminSerializer,
    RolePermissionBulkSerializer,
    SendNotificationSerializer,
    SettlementSerializer,
    SystemSettingsSerializer,
    WalletLedgerSerializer,
)
from apps.platform.services import (
    credit_wallet,
    debit_wallet,
    dispatch_event,
    log_audit,
    quote_delivery,
    run_backup,
    wallet_balance,
)
from apps.roles.models import Role

User = get_user_model()


@extend_schema_view(
    list=extend_schema(tags=["Pricing"], summary="List pricing rules"),
    create=extend_schema(tags=["Pricing"], summary="Create pricing rule"),
    retrieve=extend_schema(tags=["Pricing"], summary="Get pricing rule"),
    update=extend_schema(tags=["Pricing"], summary="Update pricing rule"),
    partial_update=extend_schema(tags=["Pricing"], summary="Patch pricing rule"),
    destroy=extend_schema(tags=["Pricing"], summary="Delete pricing rule"),
)
class PricingRuleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = PricingRuleSerializer
    queryset = PricingRule.objects.all()
    pagination_class = None

    @extend_schema(tags=["Pricing"], request=QuoteSerializer, summary="Quote delivery charge")
    @action(detail=False, methods=["post"], url_path="quote")
    def quote(self, request):
        serializer = QuoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = quote_delivery(**serializer.validated_data)
        return Response({"success": True, "data": data, "error": None})


class FinanceOverviewView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(tags=["Finance"], summary="Finance overview")
    def get(self, request):
        parcels = Parcel.objects.filter(is_deleted=False)
        revenue = parcels.aggregate(total=Sum("delivery_charge"))["total"] or Decimal("0")
        cod_total = parcels.aggregate(total=Sum("cod_amount"))["total"] or Decimal("0")
        cod_collected = (
            parcels.filter(status=Parcel.Status.DELIVERED).aggregate(total=Sum("cod_amount"))[
                "total"
            ]
            or Decimal("0")
        )
        pending_settlements = Settlement.objects.filter(
            status__in=[Settlement.Status.PENDING, Settlement.Status.PROCESSING]
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
        refunds_pending = Refund.objects.filter(status=Refund.Status.PENDING).aggregate(
            total=Sum("amount")
        )["total"] or Decimal("0")
        by_branch = list(
            parcels.values("branch_id", "branch__name")
            .annotate(
                revenue=Sum("delivery_charge"),
                cod=Sum("cod_amount"),
                parcels=Count("id"),
            )
            .order_by("-revenue")[:20]
        )
        return Response(
            {
                "success": True,
                "data": {
                    "total_revenue": str(revenue),
                    "cod_total": str(cod_total),
                    "cod_collected": str(cod_collected),
                    "cod_pending": str(cod_total - cod_collected),
                    "pending_settlements": str(pending_settlements),
                    "pending_refunds": str(refunds_pending),
                    "by_branch": [
                        {
                            "branch_id": row["branch_id"],
                            "branch_name": row["branch__name"] or "Unassigned",
                            "revenue": str(row["revenue"] or 0),
                            "cod": str(row["cod"] or 0),
                            "parcels": row["parcels"],
                        }
                        for row in by_branch
                    ],
                },
                "error": None,
            }
        )


@extend_schema_view(
    list=extend_schema(tags=["Finance"], summary="List settlements"),
    create=extend_schema(tags=["Finance"], summary="Create settlement"),
    retrieve=extend_schema(tags=["Finance"], summary="Get settlement"),
    partial_update=extend_schema(tags=["Finance"], summary="Update settlement"),
)
class SettlementViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = SettlementSerializer
    queryset = Settlement.objects.select_related("customer").all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer):
        settlement = serializer.save(created_by=self.request.user)
        log_audit(
            actor=self.request.user,
            action="SETTLEMENT_CREATE",
            summary=f"Created settlement #{settlement.id}",
            entity_type="Settlement",
            entity_id=settlement.id,
            metadata={"amount": str(settlement.amount)},
        )

    @extend_schema(tags=["Finance"], summary="Mark settlement paid")
    @action(detail=True, methods=["post"], url_path="mark-paid")
    def mark_paid(self, request, pk=None):
        settlement = self.get_object()
        settlement.status = Settlement.Status.PAID
        settlement.paid_at = timezone.now()
        settlement.save(update_fields=["status", "paid_at", "updated_at"])
        debit_wallet(
            settlement.customer,
            settlement.amount,
            reference=f"settlement:{settlement.id}",
            note="Merchant settlement payout",
        )
        log_audit(
            actor=request.user,
            action="SETTLEMENT_PAID",
            summary=f"Paid settlement #{settlement.id}",
            entity_type="Settlement",
            entity_id=settlement.id,
        )
        return Response(SettlementSerializer(settlement).data)


@extend_schema_view(
    list=extend_schema(tags=["Finance"], summary="List refunds"),
    create=extend_schema(tags=["Finance"], summary="Create refund"),
    partial_update=extend_schema(tags=["Finance"], summary="Update refund"),
)
class RefundViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = RefundSerializer
    queryset = Refund.objects.select_related("parcel").all()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer):
        refund = serializer.save(created_by=self.request.user)
        log_audit(
            actor=self.request.user,
            action="REFUND_CREATE",
            summary=f"Created refund #{refund.id}",
            entity_type="Refund",
            entity_id=refund.id,
        )

    @extend_schema(tags=["Finance"], summary="Approve refund")
    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        refund = self.get_object()
        refund.status = Refund.Status.APPROVED
        refund.save(update_fields=["status", "updated_at"])
        customer = refund.parcel.customer or refund.parcel.sender
        credit_wallet(
            customer,
            refund.amount,
            reference=f"refund:{refund.id}",
            note=f"Refund for {refund.parcel.tracking_number}",
        )
        refund.status = Refund.Status.PAID
        refund.save(update_fields=["status", "updated_at"])
        return Response(RefundSerializer(refund).data)


class WalletLedgerViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = WalletLedgerSerializer
    queryset = WalletLedger.objects.select_related("user").all()

    def get_queryset(self):
        qs = self.queryset
        user_id = self.request.query_params.get("user")
        if user_id:
            qs = qs.filter(user_id=user_id)
        return qs


class ReportsView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(tags=["Reports"], summary="Super Admin reports")
    def get(self, request):
        date_from = parse_date(request.query_params.get("from") or "")
        date_to = parse_date(request.query_params.get("to") or "")
        branch_id = request.query_params.get("branch")
        period = request.query_params.get("period", "daily")

        parcels = Parcel.objects.filter(is_deleted=False)
        if date_from:
            parcels = parcels.filter(created_at__date__gte=date_from)
        if date_to:
            parcels = parcels.filter(created_at__date__lte=date_to)
        if branch_id:
            parcels = parcels.filter(branch_id=branch_id)

        trunc = {
            "daily": TruncDate("created_at"),
            "weekly": TruncWeek("created_at"),
            "monthly": TruncMonth("created_at"),
            "yearly": TruncMonth("created_at"),
        }.get(period, TruncDate("created_at"))

        timeline = list(
            parcels.annotate(bucket=trunc)
            .values("bucket")
            .annotate(
                parcels=Count("id"),
                delivered=Count("id", filter=Q(status=Parcel.Status.DELIVERED)),
                failed=Count("id", filter=Q(status=Parcel.Status.FAILED)),
                returned=Count("id", filter=Q(status=Parcel.Status.RETURNED)),
                revenue=Sum("delivery_charge"),
                cod=Sum("cod_amount"),
            )
            .order_by("bucket")
        )

        by_branch = list(
            parcels.values("branch_id", "branch__name")
            .annotate(
                parcels=Count("id"),
                delivered=Count("id", filter=Q(status=Parcel.Status.DELIVERED)),
                revenue=Sum("delivery_charge"),
            )
            .order_by("-parcels")
        )

        by_customer = list(
            parcels.values("customer_id", "customer__username")
            .annotate(parcels=Count("id"), revenue=Sum("delivery_charge"))
            .order_by("-parcels")[:20]
        )

        summary = {
            "parcels": parcels.count(),
            "delivered": parcels.filter(status=Parcel.Status.DELIVERED).count(),
            "failed": parcels.filter(status=Parcel.Status.FAILED).count(),
            "returned": parcels.filter(status=Parcel.Status.RETURNED).count(),
            "revenue": str(parcels.aggregate(total=Sum("delivery_charge"))["total"] or 0),
            "cod": str(parcels.aggregate(total=Sum("cod_amount"))["total"] or 0),
        }

        payload = {
            "summary": summary,
            "timeline": [
                {
                    "period": row["bucket"].isoformat() if row["bucket"] else None,
                    "parcels": row["parcels"],
                    "delivered": row["delivered"],
                    "failed": row["failed"],
                    "returned": row["returned"],
                    "revenue": str(row["revenue"] or 0),
                    "cod": str(row["cod"] or 0),
                }
                for row in timeline
            ],
            "by_branch": [
                {
                    "branch_id": row["branch_id"],
                    "branch_name": row["branch__name"] or "Unassigned",
                    "parcels": row["parcels"],
                    "delivered": row["delivered"],
                    "revenue": str(row["revenue"] or 0),
                }
                for row in by_branch
            ],
            "by_customer": [
                {
                    "customer_id": row["customer_id"],
                    "customer_name": row["customer__username"] or "—",
                    "parcels": row["parcels"],
                    "revenue": str(row["revenue"] or 0),
                }
                for row in by_customer
            ],
        }

        if request.query_params.get("export") == "csv":
            buffer = StringIO()
            csv = csv_writer(buffer)
            csv.writerow(["period", "parcels", "delivered", "failed", "returned", "revenue", "cod"])
            for row in payload["timeline"]:
                csv.writerow(
                    [
                        row["period"],
                        row["parcels"],
                        row["delivered"],
                        row["failed"],
                        row["returned"],
                        row["revenue"],
                        row["cod"],
                    ]
                )
            response = HttpResponse(buffer.getvalue(), content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="reports.csv"'
            return response

        return Response({"success": True, "data": payload, "error": None})


@extend_schema_view(
    list=extend_schema(tags=["Notifications"], summary="List templates"),
    create=extend_schema(tags=["Notifications"], summary="Create template"),
    retrieve=extend_schema(tags=["Notifications"], summary="Get template"),
    update=extend_schema(tags=["Notifications"], summary="Update template"),
    partial_update=extend_schema(tags=["Notifications"], summary="Patch template"),
    destroy=extend_schema(tags=["Notifications"], summary="Delete template"),
)
class NotificationTemplateViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = NotificationTemplateSerializer
    queryset = NotificationTemplate.objects.all()
    pagination_class = None

    @extend_schema(
        tags=["Notifications"],
        request=SendNotificationSerializer,
        summary="Send notification from template event",
    )
    @action(detail=False, methods=["post"], url_path="send")
    def send(self, request):
        serializer = SendNotificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(pk=serializer.validated_data["user_id"]).first()
        if not user:
            return Response(
                {"success": False, "data": None, "error": "User not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        created = dispatch_event(
            serializer.validated_data["event_key"],
            user=user,
            context=serializer.validated_data.get("context") or {},
        )
        log_audit(
            actor=request.user,
            action="NOTIFICATION_SEND",
            summary=f"Sent {serializer.validated_data['event_key']} to {user.username}",
            entity_type="User",
            entity_id=user.id,
        )
        return Response(
            {
                "success": True,
                "data": {"created": len(created)},
                "error": None,
            }
        )


class SystemSettingsView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(tags=["Settings"], summary="Get system settings")
    def get(self, request):
        settings_obj = SystemSettings.get_solo()
        return Response(
            {
                "success": True,
                "data": SystemSettingsSerializer(settings_obj).data,
                "error": None,
            }
        )

    @extend_schema(tags=["Settings"], request=SystemSettingsSerializer, summary="Update settings")
    def patch(self, request):
        settings_obj = SystemSettings.get_solo()
        serializer = SystemSettingsSerializer(settings_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit(
            actor=request.user,
            action="SETTINGS_UPDATE",
            summary="Updated system settings",
            entity_type="SystemSettings",
            entity_id=1,
        )
        return Response({"success": True, "data": serializer.data, "error": None})


class RoleAdminViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = RoleAdminSerializer
    queryset = Role.objects.all()
    http_method_names = ["get", "patch", "head", "options"]
    pagination_class = None

    @extend_schema(tags=["Roles"], summary="List permissions catalog")
    @action(detail=False, methods=["get"], url_path="permissions")
    def permissions_catalog(self, request):
        return Response(PermissionSerializer(Permission.objects.all(), many=True).data)

    @extend_schema(
        tags=["Roles"],
        request=RolePermissionBulkSerializer,
        summary="Set role permissions",
    )
    @action(detail=True, methods=["post"], url_path="set-permissions")
    def set_permissions(self, request, pk=None):
        role = self.get_object()
        serializer = RolePermissionBulkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        items = serializer.validated_data["permissions"]
        for item in items:
            perm_id = item.get("permission")
            allowed = bool(item.get("allowed", True))
            if not perm_id:
                continue
            RolePermission.objects.update_or_create(
                role=role,
                permission_id=perm_id,
                defaults={"allowed": allowed},
            )
        log_audit(
            actor=request.user,
            action="ROLE_PERMISSIONS_UPDATE",
            summary=f"Updated permissions for {role.code}",
            entity_type="Role",
            entity_id=role.id,
        )
        return Response(RoleAdminSerializer(role).data)


class AuditLogViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.select_related("actor").all()

    def get_queryset(self):
        qs = self.queryset
        action = self.request.query_params.get("action")
        search = self.request.query_params.get("search")
        if action:
            qs = qs.filter(action__icontains=action)
        if search:
            qs = qs.filter(
                Q(summary__icontains=search)
                | Q(entity_type__icontains=search)
                | Q(actor__username__icontains=search)
            )
        return qs


class BackupJobViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = BackupJobSerializer
    queryset = BackupJob.objects.select_related("created_by").all()

    @extend_schema(tags=["Backup"], summary="Trigger manual backup")
    @action(detail=False, methods=["post"], url_path="run")
    def run(self, request):
        job = BackupJob.objects.create(
            trigger="manual",
            created_by=request.user,
            status=BackupJob.Status.PENDING,
        )
        run_backup(job)
        log_audit(
            actor=request.user,
            action="BACKUP_RUN",
            summary=f"Backup job #{job.id} → {job.status}",
            entity_type="BackupJob",
            entity_id=job.id,
            metadata={"file_path": job.file_path, "message": job.message},
        )
        return Response(BackupJobSerializer(job).data, status=status.HTTP_201_CREATED)
