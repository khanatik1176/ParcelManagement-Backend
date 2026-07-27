from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.parcels.models import Parcel, ParcelEvent

User = get_user_model()


class ParcelEventSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(
        source="created_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = ParcelEvent
        fields = ("id", "status", "note", "created_by", "created_by_name", "created_at")
        read_only_fields = fields


class ParcelSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.username", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True, allow_null=True)
    manager_name = serializers.CharField(source="manager.username", read_only=True, allow_null=True)
    deliveryman_name = serializers.CharField(
        source="deliveryman.username",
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
            "branch",
            "branch_name",
            "manager",
            "manager_name",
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
            "is_deleted",
            "events",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "tracking_number",
            "sender_name",
            "branch_name",
            "manager_name",
            "deliveryman_name",
            "events",
            "created_at",
            "updated_at",
        )


class ParcelWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parcel
        fields = (
            "sender",
            "customer",
            "branch",
            "manager",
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


class ParcelStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Parcel.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True)
