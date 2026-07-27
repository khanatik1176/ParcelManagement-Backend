from rest_framework import serializers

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
from apps.roles.models import Role


class PricingRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = PricingRule
        fields = (
            "id",
            "name",
            "rule_type",
            "amount",
            "percent",
            "min_weight_kg",
            "max_weight_kg",
            "area_name",
            "is_active",
            "priority",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class QuoteSerializer(serializers.Serializer):
    weight_kg = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, default=0)
    distance_km = serializers.DecimalField(
        max_digits=8, decimal_places=2, required=False, default=0
    )
    area = serializers.CharField(required=False, allow_blank=True, default="")
    cod_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, default=0
    )
    express = serializers.BooleanField(required=False, default=False)


class SettlementSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.username", read_only=True)

    class Meta:
        model = Settlement
        fields = (
            "id",
            "customer",
            "customer_name",
            "amount",
            "status",
            "period_start",
            "period_end",
            "reference",
            "notes",
            "paid_at",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("paid_at", "created_by", "created_at", "updated_at")


class RefundSerializer(serializers.ModelSerializer):
    tracking_number = serializers.CharField(source="parcel.tracking_number", read_only=True)

    class Meta:
        model = Refund
        fields = (
            "id",
            "parcel",
            "tracking_number",
            "amount",
            "reason",
            "status",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_by", "created_at", "updated_at")


class WalletLedgerSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = WalletLedger
        fields = (
            "id",
            "user",
            "username",
            "entry_type",
            "amount",
            "balance_after",
            "reference",
            "note",
            "created_at",
        )
        read_only_fields = fields


class NotificationTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = (
            "id",
            "name",
            "event_key",
            "channel",
            "subject",
            "body",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")


class SendNotificationSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    event_key = serializers.CharField()
    context = serializers.DictField(required=False)


class SystemSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemSettings
        fields = (
            "id",
            "company_name",
            "company_email",
            "company_phone",
            "company_address",
            "currency",
            "language",
            "tax_percent",
            "deliveryman_commission_percent",
            "invoice_prefix",
            "barcode_enabled",
            "sms_gateway_enabled",
            "sms_api_key",
            "email_gateway_enabled",
            "payment_gateway_enabled",
            "payment_gateway_key",
            "branding_primary_color",
            "updated_at",
        )
        read_only_fields = ("id", "updated_at")


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ("id", "code", "name", "module", "description")


class RolePermissionSerializer(serializers.ModelSerializer):
    permission_code = serializers.CharField(source="permission.code", read_only=True)
    permission_name = serializers.CharField(source="permission.name", read_only=True)
    module = serializers.CharField(source="permission.module", read_only=True)

    class Meta:
        model = RolePermission
        fields = (
            "id",
            "role",
            "permission",
            "permission_code",
            "permission_name",
            "module",
            "allowed",
        )


class RoleAdminSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = (
            "id",
            "code",
            "name",
            "description",
            "is_active",
            "permissions",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("code", "created_at", "updated_at")

    def get_permissions(self, obj):
        links = obj.role_permissions.select_related("permission").all()
        return RolePermissionSerializer(links, many=True).data


class RolePermissionBulkSerializer(serializers.Serializer):
    permissions = serializers.ListField(
        child=serializers.DictField(),
        allow_empty=True,
    )


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor",
            "actor_name",
            "action",
            "entity_type",
            "entity_id",
            "summary",
            "metadata",
            "ip_address",
            "created_at",
        )
        read_only_fields = fields


class BackupJobSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.username", read_only=True)

    class Meta:
        model = BackupJob
        fields = (
            "id",
            "status",
            "trigger",
            "file_path",
            "file_size",
            "message",
            "created_by",
            "created_by_name",
            "started_at",
            "finished_at",
            "created_at",
        )
        read_only_fields = fields
