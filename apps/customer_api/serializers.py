from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.customer_api.models import CustomerNotification, CustomerProfile, SupportTicket
from apps.manager_api.models import Pickup
from apps.parcels.models import Parcel
from apps.parcels.serializers import ParcelEventSerializer

User = get_user_model()


class CustomerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerProfile
        fields = (
            "business_name",
            "bank_name",
            "bank_account",
            "pickup_address",
            "updated_at",
        )


class CustomerUserSerializer(serializers.ModelSerializer):
    profile = CustomerProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "profile",
        )
        read_only_fields = ("id", "username", "profile")


class CustomerProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "phone")


class CustomerBusinessSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerProfile
        fields = ("business_name", "bank_name", "bank_account", "pickup_address")


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField(min_length=8)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class CustomerParcelSerializer(serializers.ModelSerializer):
    events = ParcelEventSerializer(many=True, read_only=True)

    class Meta:
        model = Parcel
        fields = (
            "id",
            "tracking_number",
            "recipient_name",
            "recipient_phone",
            "recipient_alt_phone",
            "recipient_address",
            "recipient_area",
            "recipient_landmark",
            "weight_kg",
            "product_type",
            "description",
            "declared_value",
            "cod_amount",
            "delivery_charge",
            "delivery_instruction",
            "status",
            "notes",
            "events",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("tracking_number", "status", "events", "created_at", "updated_at")


class CustomerParcelWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parcel
        fields = (
            "recipient_name",
            "recipient_phone",
            "recipient_alt_phone",
            "recipient_address",
            "recipient_area",
            "recipient_landmark",
            "weight_kg",
            "product_type",
            "description",
            "declared_value",
            "cod_amount",
            "delivery_instruction",
            "notes",
        )


class CustomerPickupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pickup
        fields = (
            "id",
            "address",
            "scheduled_at",
            "status",
            "notes",
            "parcel",
            "created_at",
        )
        read_only_fields = ("status", "created_at")


class SupportTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportTicket
        fields = ("id", "subject", "message", "status", "created_at", "updated_at")
        read_only_fields = ("status", "created_at", "updated_at")


class CustomerNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerNotification
        fields = ("id", "title", "body", "is_read", "created_at")
