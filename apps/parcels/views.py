import uuid

from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.common.permissions import IsSuperAdmin
from apps.parcels.models import Parcel, ParcelEvent
from apps.parcels.serializers import (
    ParcelSerializer,
    ParcelStatusSerializer,
    ParcelWriteSerializer,
)


def generate_tracking_number() -> str:
    return f"PM{timezone.now().strftime('%y%m%d')}{uuid.uuid4().hex[:8].upper()}"


@extend_schema_view(
    list=extend_schema(tags=["Parcels"], summary="List parcels"),
    retrieve=extend_schema(tags=["Parcels"], summary="Get parcel"),
    create=extend_schema(tags=["Parcels"], summary="Create parcel"),
    update=extend_schema(tags=["Parcels"], summary="Update parcel"),
    partial_update=extend_schema(tags=["Parcels"], summary="Patch parcel"),
    destroy=extend_schema(tags=["Parcels"], summary="Soft-delete parcel"),
)
class ParcelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    queryset = Parcel.objects.select_related(
        "sender",
        "customer",
        "branch",
        "manager",
        "deliveryman",
    ).prefetch_related("events")

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ParcelWriteSerializer
        return ParcelSerializer

    def get_queryset(self):
        qs = self.queryset
        include_deleted = self.request.query_params.get("include_deleted") == "1"
        if not include_deleted and self.action == "list":
            qs = qs.filter(is_deleted=False)

        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(tracking_number__icontains=search)
                | Q(recipient_name__icontains=search)
                | Q(recipient_phone__icontains=search)
            )

        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)

        branch = self.request.query_params.get("branch")
        if branch:
            qs = qs.filter(branch_id=branch)

        return qs

    def perform_create(self, serializer):
        from decimal import Decimal

        from apps.platform.services import quote_delivery

        data = serializer.validated_data
        kwargs = {}
        if not data.get("delivery_charge") or Decimal(data.get("delivery_charge") or 0) == 0:
            quote = quote_delivery(
                weight_kg=data.get("weight_kg") or 0,
                area=data.get("recipient_area") or "",
                cod_amount=data.get("cod_amount") or 0,
            )
            kwargs["delivery_charge"] = Decimal(quote["delivery_charge"])
        parcel = serializer.save(tracking_number=generate_tracking_number(), **kwargs)
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Parcel created",
            created_by=self.request.user,
        )

    def destroy(self, request, *args, **kwargs):
        parcel = self.get_object()
        parcel.is_deleted = True
        parcel.save(update_fields=["is_deleted", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Parcel soft-deleted",
            created_by=request.user,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=ParcelStatusSerializer, responses={200: ParcelSerializer})
    @action(detail=True, methods=["post"], url_path="force-status")
    def force_status(self, request, pk=None):
        parcel = self.get_object()
        serializer = ParcelStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parcel.status = serializer.validated_data["status"]
        parcel.save(update_fields=["status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note=serializer.validated_data.get("note") or "Force status update",
            created_by=request.user,
        )
        return Response(ParcelSerializer(parcel).data)

    @extend_schema(responses={200: ParcelSerializer})
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        parcel = self.get_object()
        parcel.status = Parcel.Status.CANCELLED
        parcel.save(update_fields=["status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Cancelled by SuperAdmin",
            created_by=request.user,
        )
        return Response(ParcelSerializer(parcel).data)

    @extend_schema(responses={200: ParcelSerializer})
    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        parcel = self.get_object()
        parcel.is_deleted = False
        parcel.save(update_fields=["is_deleted", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Parcel restored",
            created_by=request.user,
        )
        return Response(ParcelSerializer(parcel).data)
