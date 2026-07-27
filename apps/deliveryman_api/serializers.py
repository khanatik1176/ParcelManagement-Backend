from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.deliveryman_api.models import (
    Attendance,
    CODCollection,
    DeliveryProof,
    DeliverymanProfile,
    ParcelAssignment,
)
from apps.parcels.models import Parcel
from apps.parcels.serializers import ParcelEventSerializer

User = get_user_model()


class DeliverymanProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliverymanProfile
        fields = ("vehicle_type", "vehicle_number", "emergency_contact", "updated_at")


class DeliverymanUserSerializer(serializers.ModelSerializer):
    profile = DeliverymanProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "branch",
            "profile",
        )
        read_only_fields = ("id", "username", "branch", "profile")


class DeliverymanProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "phone")


class DeliverymanVehicleSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliverymanProfile
        fields = ("vehicle_type", "vehicle_number", "emergency_contact")


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField(min_length=8)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class DeliverymanParcelSerializer(serializers.ModelSerializer):
    events = ParcelEventSerializer(many=True, read_only=True)
    assignment_status = serializers.SerializerMethodField()

    class Meta:
        model = Parcel
        fields = (
            "id",
            "tracking_number",
            "recipient_name",
            "recipient_phone",
            "recipient_address",
            "recipient_area",
            "recipient_landmark",
            "status",
            "cod_amount",
            "delivery_charge",
            "delivery_instruction",
            "events",
            "assignment_status",
            "created_at",
            "updated_at",
        )

    def get_assignment_status(self, obj):
        if hasattr(obj, "assignment"):
            return obj.assignment.status
        return None


class DeliveryStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            ("PICKED", "Picked"),
            ("OUT_FOR_DELIVERY", "Out for delivery"),
            ("DELIVERED", "Delivered"),
            ("FAILED", "Failed"),
            ("RETURNED", "Returned"),
            ("HOLD", "Hold"),
        ]
    )
    note = serializers.CharField(required=False, allow_blank=True)
    failure_reason = serializers.CharField(required=False, allow_blank=True)


class CODCollectionSerializer(serializers.ModelSerializer):
    tracking_number = serializers.CharField(source="parcel.tracking_number", read_only=True)

    class Meta:
        model = CODCollection
        fields = (
            "id",
            "parcel",
            "tracking_number",
            "amount_expected",
            "amount_received",
            "proof_note",
            "collected_at",
        )
        read_only_fields = ("collected_at",)


class CODCollectSerializer(serializers.Serializer):
    amount_received = serializers.DecimalField(max_digits=12, decimal_places=2)
    proof_note = serializers.CharField(required=False, allow_blank=True)


class DeliveryProofSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryProof
        fields = ("photo_url", "signature", "otp_verified", "note")


class ReturnParcelSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(
        choices=[
            ("CUSTOMER_UNAVAILABLE", "Customer unavailable"),
            ("WRONG_ADDRESS", "Wrong address"),
            ("REFUSED", "Refused"),
            ("DAMAGED", "Damaged"),
        ]
    )
    note = serializers.CharField(required=False, allow_blank=True)


class AttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = (
            "id",
            "check_in",
            "check_out",
            "check_in_lat",
            "check_in_lng",
            "check_out_lat",
            "check_out_lng",
        )
        read_only_fields = fields
