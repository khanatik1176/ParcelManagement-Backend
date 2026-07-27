from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.parcels.models import Parcel
from apps.parcels.serializers import ParcelEventSerializer
from apps.receiver_api.models import DeliveryFeedback, ReceiverNotification

User = get_user_model()


class ReceiverUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
        )
        read_only_fields = ("id", "username")


class ReceiverProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "phone")


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField(min_length=8)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class ReceiverParcelSerializer(serializers.ModelSerializer):
    events = ParcelEventSerializer(many=True, read_only=True)
    deliveryman_name = serializers.CharField(
        source="deliveryman.username",
        read_only=True,
        allow_null=True,
    )
    sender_name = serializers.CharField(
        source="sender.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Parcel
        fields = (
            "id",
            "tracking_number",
            "sender_name",
            "deliveryman_name",
            "recipient_name",
            "recipient_phone",
            "recipient_alt_phone",
            "recipient_address",
            "recipient_area",
            "recipient_landmark",
            "status",
            "cod_amount",
            "delivery_charge",
            "delivery_instruction",
            "product_type",
            "description",
            "declared_value",
            "weight_kg",
            "events",
            "created_at",
            "updated_at",
        )


class TrackParcelSerializer(serializers.Serializer):
    tracking_number = serializers.CharField()


class RefuseParcelSerializer(serializers.Serializer):
    reason = serializers.ChoiceField(
        choices=[
            ("NOT_ORDERED", "Not ordered"),
            ("DAMAGED", "Damaged"),
            ("WRONG_ITEM", "Wrong item"),
            ("LATE", "Too late"),
            ("OTHER", "Other"),
        ]
    )
    note = serializers.CharField(required=False, allow_blank=True)


class ConfirmDeliverySerializer(serializers.Serializer):
    otp = serializers.CharField(required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)


class DeliveryFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryFeedback
        fields = ("id", "parcel", "rating", "comment", "created_at")
        read_only_fields = ("id", "parcel", "created_at")


class ReceiverNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReceiverNotification
        fields = ("id", "title", "body", "is_read", "created_at")
