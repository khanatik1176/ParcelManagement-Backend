from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.manager_api.models import Complaint, InventoryItem, Pickup
from apps.parcels.models import Parcel
from apps.parcels.serializers import ParcelEventSerializer
from apps.roles.models import Role
from apps.roles.serializers import RoleSerializer

User = get_user_model()


class ManagerParcelSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.username", read_only=True)
    deliveryman_name = serializers.CharField(
        source="deliveryman.username",
        read_only=True,
        allow_null=True,
    )
    customer_name = serializers.CharField(
        source="customer.username",
        read_only=True,
        allow_null=True,
    )
    events = ParcelEventSerializer(many=True, read_only=True)

    class Meta:
        model = Parcel
        fields = (
            "id",
            "tracking_number",
            "sender",
            "sender_name",
            "customer",
            "customer_name",
            "branch",
            "manager",
            "deliveryman",
            "deliveryman_name",
            "recipient_name",
            "recipient_address",
            "recipient_phone",
            "status",
            "weight_kg",
            "delivery_charge",
            "cod_amount",
            "notes",
            "events",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "tracking_number",
            "sender",
            "sender_name",
            "customer_name",
            "branch",
            "manager",
            "deliveryman_name",
            "events",
            "created_at",
            "updated_at",
        )


class ManagerParcelWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parcel
        fields = (
            "customer",
            "deliveryman",
            "recipient_name",
            "recipient_address",
            "recipient_phone",
            "status",
            "weight_kg",
            "delivery_charge",
            "cod_amount",
            "notes",
        )


class AssignDeliverymanSerializer(serializers.Serializer):
    deliveryman_id = serializers.IntegerField()
    note = serializers.CharField(required=False, allow_blank=True)


class BulkAssignSerializer(serializers.Serializer):
    parcel_ids = serializers.ListField(
        child=serializers.IntegerField(),
        min_length=1,
    )
    deliveryman_id = serializers.IntegerField()


class ManagerCustomerSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "role",
            "branch",
            "is_active",
            "date_joined",
        )
        read_only_fields = ("id", "role", "branch", "is_active", "date_joined")


class ManagerCustomerCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
            "phone",
        )

    def create(self, validated_data):
        password = validated_data.pop("password")
        validate_password(password)
        branch = self.context["branch"]
        role = Role.objects.get(code=Role.Code.CUSTOMER)
        user = User(**validated_data, role=role, branch=branch)
        user.set_password(password)
        user.save()
        return user


class ManagerDeliverymanSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "is_active",
        )


class PickupSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.username",
        read_only=True,
        allow_null=True,
    )
    deliveryman_name = serializers.CharField(
        source="deliveryman.username",
        read_only=True,
        allow_null=True,
    )
    parcel_tracking = serializers.CharField(
        source="parcel.tracking_number",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Pickup
        fields = (
            "id",
            "branch",
            "customer",
            "customer_name",
            "parcel",
            "parcel_tracking",
            "deliveryman",
            "deliveryman_name",
            "address",
            "scheduled_at",
            "status",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "branch",
            "customer_name",
            "parcel_tracking",
            "deliveryman_name",
            "created_at",
            "updated_at",
        )


class ComplaintSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source="customer.username",
        read_only=True,
        allow_null=True,
    )
    parcel_tracking = serializers.CharField(
        source="parcel.tracking_number",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Complaint
        fields = (
            "id",
            "branch",
            "parcel",
            "parcel_tracking",
            "customer",
            "customer_name",
            "complaint_type",
            "subject",
            "description",
            "status",
            "resolution_note",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "branch",
            "parcel_tracking",
            "customer_name",
            "created_at",
            "updated_at",
        )


class InventoryItemSerializer(serializers.ModelSerializer):
    tracking_number = serializers.CharField(
        source="parcel.tracking_number",
        read_only=True,
    )

    class Meta:
        model = InventoryItem
        fields = (
            "id",
            "branch",
            "parcel",
            "tracking_number",
            "rack",
            "warehouse_location",
            "direction",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("branch", "tracking_number", "created_at", "updated_at")
