from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsDeliveryMan
from apps.deliveryman_api.models import (
    Attendance,
    CODCollection,
    DeliveryProof,
    DeliverymanProfile,
    ParcelAssignment,
)
from apps.deliveryman_api.serializers import (
    AttendanceSerializer,
    ChangePasswordSerializer,
    CODCollectSerializer,
    CODCollectionSerializer,
    DeliverymanParcelSerializer,
    DeliverymanProfileUpdateSerializer,
    DeliverymanUserSerializer,
    DeliverymanVehicleSerializer,
    DeliveryProofSerializer,
    DeliveryStatusSerializer,
    ReturnParcelSerializer,
)
from apps.parcels.models import Parcel, ParcelEvent

User = get_user_model()


def get_or_create_profile(user):
    profile, _ = DeliverymanProfile.objects.get_or_create(user=user)
    return profile


def deliveryman_parcels(user):
    return (
        Parcel.objects.filter(deliveryman=user, is_deleted=False)
        .select_related("assignment")
        .prefetch_related("events")
    )


class DeliverymanMixin:
    permission_classes = [IsDeliveryMan]


@extend_schema(tags=["Deliveryman Dashboard"], summary="Deliveryman dashboard")
class DeliverymanDashboardView(DeliverymanMixin, APIView):
    def get(self, request):
        user = request.user
        today = timezone.localdate()
        parcels = deliveryman_parcels(user)
        today_delivered = parcels.filter(
            status=Parcel.Status.DELIVERED,
            updated_at__date=today,
        ).count()
        cod_collected = (
            CODCollection.objects.filter(deliveryman=user, collected_at__date=today).aggregate(
                total=Sum("amount_received")
            )["total"]
            or Decimal("0")
        )
        earnings = (
            parcels.filter(status=Parcel.Status.DELIVERED).aggregate(
                total=Sum("delivery_charge")
            )["total"]
            or Decimal("0")
        )
        return Response(
            {
                "success": True,
                "data": {
                    "assigned_parcels": parcels.count(),
                    "delivered_today": today_delivered,
                    "pending": parcels.exclude(
                        status__in=[
                            Parcel.Status.DELIVERED,
                            Parcel.Status.RETURNED,
                            Parcel.Status.CANCELLED,
                        ]
                    ).count(),
                    "failed": parcels.filter(status=Parcel.Status.FAILED).count(),
                    "earnings_total": str(earnings),
                    "cod_collected_today": str(cod_collected),
                },
                "error": None,
            }
        )


class DeliverymanProfileView(DeliverymanMixin, APIView):
    @extend_schema(tags=["Deliveryman Profile"], responses={200: DeliverymanUserSerializer})
    def get(self, request):
        get_or_create_profile(request.user)
        return Response(
            {
                "success": True,
                "data": DeliverymanUserSerializer(request.user).data,
                "error": None,
            }
        )

    @extend_schema(tags=["Deliveryman Profile"], request=DeliverymanProfileUpdateSerializer)
    def patch(self, request):
        serializer = DeliverymanProfileUpdateSerializer(
            request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "data": DeliverymanUserSerializer(request.user).data,
                "error": None,
            }
        )


class DeliverymanVehicleView(DeliverymanMixin, APIView):
    @extend_schema(tags=["Deliveryman Profile"], request=DeliverymanVehicleSerializer)
    def patch(self, request):
        profile = get_or_create_profile(request.user)
        serializer = DeliverymanVehicleSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "data": DeliverymanUserSerializer(request.user).data,
                "error": None,
            }
        )


class DeliverymanChangePasswordView(DeliverymanMixin, APIView):
    @extend_schema(tags=["Deliveryman Profile"], request=ChangePasswordSerializer)
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            raise ValidationError({"current_password": "Incorrect password."})
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"success": True, "data": {"message": "Password updated"}, "error": None})


@extend_schema_view(
    list=extend_schema(tags=["Deliveryman Parcels"], summary="Assigned parcels"),
    retrieve=extend_schema(tags=["Deliveryman Parcels"], summary="Parcel detail"),
)
class DeliverymanParcelViewSet(
    DeliverymanMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = DeliverymanParcelSerializer

    def get_queryset(self):
        qs = deliveryman_parcels(self.request.user)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    @extend_schema(tags=["Deliveryman Parcels"], request=None)
    @action(detail=True, methods=["post"], url_path="accept")
    def accept(self, request, pk=None):
        parcel = self.get_object()
        assignment, _ = ParcelAssignment.objects.get_or_create(
            parcel=parcel,
            defaults={"deliveryman": request.user},
        )
        assignment.deliveryman = request.user
        assignment.status = ParcelAssignment.Status.ACCEPTED
        assignment.save()
        return Response(DeliverymanParcelSerializer(parcel).data)

    @extend_schema(tags=["Deliveryman Parcels"])
    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        parcel = self.get_object()
        assignment, _ = ParcelAssignment.objects.get_or_create(
            parcel=parcel,
            defaults={"deliveryman": request.user},
        )
        assignment.status = ParcelAssignment.Status.REJECTED
        assignment.reject_reason = request.data.get("reason", "")
        assignment.save()
        parcel.deliveryman = None
        parcel.status = Parcel.Status.PENDING
        parcel.save(update_fields=["deliveryman", "status", "updated_at"])
        return Response(DeliverymanParcelSerializer(parcel).data)

    @extend_schema(tags=["Deliveryman Delivery"], request=DeliveryStatusSerializer)
    @action(detail=True, methods=["post"], url_path="update-status")
    def update_status(self, request, pk=None):
        parcel = self.get_object()
        serializer = DeliveryStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        note = serializer.validated_data.get("note") or serializer.validated_data.get(
            "failure_reason", ""
        )
        parcel.status = new_status
        parcel.save(update_fields=["status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=new_status,
            note=note or f"Updated to {new_status}",
            created_by=request.user,
        )
        return Response(DeliverymanParcelSerializer(parcel).data)

    @extend_schema(tags=["Deliveryman Delivery"], request=DeliveryProofSerializer)
    @action(detail=True, methods=["post"], url_path="upload-proof")
    def upload_proof(self, request, pk=None):
        parcel = self.get_object()
        serializer = DeliveryProofSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        DeliveryProof.objects.create(
            parcel=parcel,
            deliveryman=request.user,
            **serializer.validated_data,
        )
        return Response({"success": True, "data": {"message": "Proof uploaded"}, "error": None})

    @extend_schema(tags=["Deliveryman COD"], request=CODCollectSerializer)
    @action(detail=True, methods=["post"], url_path="collect-cod")
    def collect_cod(self, request, pk=None):
        parcel = self.get_object()
        serializer = CODCollectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = CODCollection.objects.create(
            parcel=parcel,
            deliveryman=request.user,
            amount_expected=parcel.cod_amount,
            amount_received=serializer.validated_data["amount_received"],
            proof_note=serializer.validated_data.get("proof_note", ""),
        )
        return Response(CODCollectionSerializer(record).data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["Deliveryman Returns"], request=ReturnParcelSerializer)
    @action(detail=True, methods=["post"], url_path="return")
    def return_parcel(self, request, pk=None):
        parcel = self.get_object()
        serializer = ReturnParcelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parcel.status = Parcel.Status.RETURNED
        parcel.save(update_fields=["status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=Parcel.Status.RETURNED,
            note=f"{serializer.validated_data['reason']}: {serializer.validated_data.get('note', '')}",
            created_by=request.user,
        )
        return Response(DeliverymanParcelSerializer(parcel).data)


@extend_schema(tags=["Deliveryman Route"], summary="Route summary (maps integration stub)")
class DeliverymanRouteView(DeliverymanMixin, APIView):
    def get(self, request):
        from apps.platform.services import build_maps_url

        parcels = deliveryman_parcels(request.user).exclude(
            status__in=[Parcel.Status.DELIVERED, Parcel.Status.CANCELLED, Parcel.Status.RETURNED]
        )
        stops = [
            {
                "tracking_number": p.tracking_number,
                "recipient_name": p.recipient_name,
                "address": p.recipient_address,
                "area": p.recipient_area,
                "phone": p.recipient_phone,
                "status": p.status,
            }
            for p in parcels[:20]
        ]
        return Response(
            {
                "success": True,
                "data": {
                    "stops": stops,
                    "estimated_distance_km": round(len(stops) * 2.5, 1),
                    "estimated_time_minutes": len(stops) * 12,
                    "maps_url": build_maps_url(stops),
                },
                "error": None,
            }
        )


@extend_schema(tags=["Deliveryman COD"], summary="COD collection summary")
class DeliverymanCODSummaryView(DeliverymanMixin, APIView):
    def get(self, request):
        records = CODCollection.objects.filter(deliveryman=request.user)
        total = records.aggregate(total=Sum("amount_received"))["total"] or Decimal("0")
        return Response(
            {
                "success": True,
                "data": {
                    "total_collected": str(total),
                    "records": CODCollectionSerializer(records[:50], many=True).data,
                },
                "error": None,
            }
        )


@extend_schema(tags=["Deliveryman Earnings"], summary="Earnings breakdown")
class DeliverymanEarningsView(DeliverymanMixin, APIView):
    def get(self, request):
        from apps.platform.services import earnings_for_deliveryman

        return Response(
            {
                "success": True,
                "data": earnings_for_deliveryman(request.user),
                "error": None,
            }
        )


@extend_schema(tags=["Deliveryman Attendance"], summary="Attendance records")
class DeliverymanAttendanceView(DeliverymanMixin, APIView):
    def get(self, request):
        qs = Attendance.objects.filter(deliveryman=request.user)[:30]
        return Response(
            {
                "success": True,
                "data": AttendanceSerializer(qs, many=True).data,
                "error": None,
            }
        )

    @extend_schema(tags=["Deliveryman Attendance"], summary="Check in")
    def post(self, request):
        action_type = request.data.get("action", "check_in")
        if action_type == "check_out":
            record = Attendance.objects.filter(
                deliveryman=request.user, check_out__isnull=True
            ).first()
            if not record:
                raise ValidationError("No active check-in found.")
            record.check_out = timezone.now()
            record.check_out_lat = request.data.get("lat")
            record.check_out_lng = request.data.get("lng")
            record.save()
            return Response(
                {"success": True, "data": AttendanceSerializer(record).data, "error": None}
            )

        record = Attendance.objects.create(
            deliveryman=request.user,
            check_in=timezone.now(),
            check_in_lat=request.data.get("lat"),
            check_in_lng=request.data.get("lng"),
        )
        return Response(
            {"success": True, "data": AttendanceSerializer(record).data, "error": None}
        )
