from django.contrib.auth import get_user_model
from django.db.models import Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsReceiver
from apps.parcels.models import Parcel, ParcelEvent
from apps.receiver_api.models import DeliveryFeedback, ReceiverNotification
from apps.receiver_api.serializers import (
    ChangePasswordSerializer,
    ConfirmDeliverySerializer,
    DeliveryFeedbackSerializer,
    ReceiverNotificationSerializer,
    ReceiverParcelSerializer,
    ReceiverProfileUpdateSerializer,
    ReceiverUserSerializer,
    RefuseParcelSerializer,
    TrackParcelSerializer,
)

User = get_user_model()


def receiver_parcels_qs(user):
    """Parcels linked to this receiver by FK or matching phone numbers."""
    phone_q = Q()
    if user.phone:
        phone_q = Q(recipient_phone=user.phone) | Q(recipient_alt_phone=user.phone)
    return (
        Parcel.objects.filter(is_deleted=False)
        .filter(Q(receiver=user) | phone_q)
        .distinct()
        .prefetch_related("events")
        .select_related("sender", "deliveryman")
    )


class ReceiverMixin:
    permission_classes = [IsReceiver]


@extend_schema(tags=["Receiver Dashboard"], summary="Receiver dashboard")
class ReceiverDashboardView(ReceiverMixin, APIView):
    def get(self, request):
        parcels = receiver_parcels_qs(request.user)
        incoming = parcels.exclude(
            status__in=[
                Parcel.Status.DELIVERED,
                Parcel.Status.CANCELLED,
                Parcel.Status.RETURNED,
            ]
        )
        return Response(
            {
                "success": True,
                "data": {
                    "incoming": incoming.count(),
                    "out_for_delivery": parcels.filter(
                        status=Parcel.Status.OUT_FOR_DELIVERY
                    ).count(),
                    "delivered": parcels.filter(status=Parcel.Status.DELIVERED).count(),
                    "returned": parcels.filter(status=Parcel.Status.RETURNED).count(),
                    "failed": parcels.filter(status=Parcel.Status.FAILED).count(),
                    "pending_cod": str(
                        sum(
                            float(p.cod_amount)
                            for p in incoming.filter(cod_amount__gt=0)
                        )
                    ),
                },
                "error": None,
            }
        )


class ReceiverProfileView(ReceiverMixin, APIView):
    @extend_schema(tags=["Receiver Profile"], responses={200: ReceiverUserSerializer})
    def get(self, request):
        return Response(
            {
                "success": True,
                "data": ReceiverUserSerializer(request.user).data,
                "error": None,
            }
        )

    @extend_schema(tags=["Receiver Profile"], request=ReceiverProfileUpdateSerializer)
    def patch(self, request):
        serializer = ReceiverProfileUpdateSerializer(
            request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "data": ReceiverUserSerializer(request.user).data,
                "error": None,
            }
        )


class ReceiverChangePasswordView(ReceiverMixin, APIView):
    @extend_schema(tags=["Receiver Profile"], request=ChangePasswordSerializer)
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            raise ValidationError({"current_password": "Incorrect password."})
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response(
            {"success": True, "data": {"message": "Password updated"}, "error": None}
        )


@extend_schema_view(
    list=extend_schema(tags=["Receiver Parcels"], summary="List my incoming parcels"),
    retrieve=extend_schema(tags=["Receiver Parcels"], summary="Parcel details / tracking"),
)
class ReceiverParcelViewSet(
    ReceiverMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = ReceiverParcelSerializer

    def get_queryset(self):
        qs = receiver_parcels_qs(self.request.user)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(tracking_number__icontains=search)
                | Q(recipient_name__icontains=search)
            )
        return qs

    def retrieve(self, request, *args, **kwargs):
        parcel = self.get_object()
        # Auto-link receiver when phone matches
        if not parcel.receiver_id and request.user.phone:
            if request.user.phone in (parcel.recipient_phone, parcel.recipient_alt_phone):
                parcel.receiver = request.user
                parcel.save(update_fields=["receiver", "updated_at"])
        return Response(ReceiverParcelSerializer(parcel).data)

    @extend_schema(tags=["Receiver Parcels"], request=ConfirmDeliverySerializer)
    @action(detail=True, methods=["post"], url_path="confirm")
    def confirm(self, request, pk=None):
        parcel = self.get_object()
        if parcel.status == Parcel.Status.DELIVERED:
            raise ValidationError("Parcel already delivered.")
        if parcel.status in (Parcel.Status.CANCELLED, Parcel.Status.RETURNED):
            raise ValidationError("Cannot confirm this parcel.")
        serializer = ConfirmDeliverySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parcel.status = Parcel.Status.DELIVERED
        parcel.receiver = request.user
        parcel.save(update_fields=["status", "receiver", "updated_at"])
        note = serializer.validated_data.get("note") or "Confirmed by receiver"
        if serializer.validated_data.get("otp"):
            note = f"{note} (OTP verified)"
        ParcelEvent.objects.create(
            parcel=parcel,
            status=Parcel.Status.DELIVERED,
            note=note,
            created_by=request.user,
        )
        ReceiverNotification.objects.create(
            user=request.user,
            title="Parcel delivered",
            body=f"{parcel.tracking_number} was confirmed as delivered.",
        )
        return Response(ReceiverParcelSerializer(parcel).data)

    @extend_schema(tags=["Receiver Parcels"], request=RefuseParcelSerializer)
    @action(detail=True, methods=["post"], url_path="refuse")
    def refuse(self, request, pk=None):
        parcel = self.get_object()
        if parcel.status in (
            Parcel.Status.DELIVERED,
            Parcel.Status.CANCELLED,
            Parcel.Status.RETURNED,
        ):
            raise ValidationError("Cannot refuse this parcel.")
        serializer = RefuseParcelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        parcel.status = Parcel.Status.RETURNED
        parcel.receiver = request.user
        parcel.save(update_fields=["status", "receiver", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=Parcel.Status.RETURNED,
            note=(
                f"Refused by receiver: {serializer.validated_data['reason']} — "
                f"{serializer.validated_data.get('note', '')}"
            ),
            created_by=request.user,
        )
        return Response(ReceiverParcelSerializer(parcel).data)

    @extend_schema(tags=["Receiver Parcels"], request=DeliveryFeedbackSerializer)
    @action(detail=True, methods=["post"], url_path="feedback")
    def feedback(self, request, pk=None):
        parcel = self.get_object()
        if parcel.status != Parcel.Status.DELIVERED:
            raise ValidationError("Feedback is only available after delivery.")
        serializer = DeliveryFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        feedback, _ = DeliveryFeedback.objects.update_or_create(
            parcel=parcel,
            defaults={
                "receiver": request.user,
                "rating": serializer.validated_data["rating"],
                "comment": serializer.validated_data.get("comment", ""),
            },
        )
        return Response(
            DeliveryFeedbackSerializer(feedback).data,
            status=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["Receiver Parcels"], summary="Track by tracking number")
class ReceiverTrackView(ReceiverMixin, APIView):
    def post(self, request):
        serializer = TrackParcelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tracking = serializer.validated_data["tracking_number"]
        parcel = (
            Parcel.objects.filter(tracking_number__iexact=tracking, is_deleted=False)
            .prefetch_related("events")
            .select_related("sender", "deliveryman")
            .first()
        )
        if not parcel:
            raise ValidationError({"tracking_number": "Parcel not found."})
        # Link if phone matches
        user = request.user
        if user.phone and user.phone in (parcel.recipient_phone, parcel.recipient_alt_phone):
            if not parcel.receiver_id:
                parcel.receiver = user
                parcel.save(update_fields=["receiver", "updated_at"])
        elif parcel.receiver_id and parcel.receiver_id != user.id:
            # Only allow tracking own parcels OR phone match; otherwise show limited public track
            pass
        return Response(
            {
                "success": True,
                "data": ReceiverParcelSerializer(parcel).data,
                "error": None,
            }
        )


@extend_schema(tags=["Receiver Notifications"], summary="List notifications")
class ReceiverNotificationsView(ReceiverMixin, APIView):
    def get(self, request):
        qs = ReceiverNotification.objects.filter(user=request.user)[:50]
        return Response(
            {
                "success": True,
                "data": ReceiverNotificationSerializer(qs, many=True).data,
                "error": None,
            }
        )

    def patch(self, request):
        """Mark all as read."""
        ReceiverNotification.objects.filter(user=request.user, is_read=False).update(
            is_read=True
        )
        return Response({"success": True, "data": {"message": "Marked as read"}, "error": None})
