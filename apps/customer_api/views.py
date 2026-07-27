import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.branches.models import Branch
from apps.common.permissions import IsCustomer
from apps.customer_api.models import CustomerNotification, CustomerProfile, SupportTicket
from apps.customer_api.serializers import (
    ChangePasswordSerializer,
    CustomerBusinessSerializer,
    CustomerNotificationSerializer,
    CustomerParcelSerializer,
    CustomerParcelWriteSerializer,
    CustomerPickupSerializer,
    CustomerProfileUpdateSerializer,
    CustomerUserSerializer,
    SupportTicketSerializer,
)
from apps.manager_api.models import Pickup
from apps.parcels.models import Parcel, ParcelEvent
from apps.roles.models import Role

User = get_user_model()


def generate_tracking_number() -> str:
    return f"PM{timezone.now().strftime('%y%m%d')}{uuid.uuid4().hex[:8].upper()}"


def customer_parcels_qs(user):
    return Parcel.objects.filter(is_deleted=False).filter(
        Q(sender=user) | Q(customer=user)
    )


def get_or_create_profile(user):
    profile, _ = CustomerProfile.objects.get_or_create(user=user)
    return profile


class CustomerMixin:
    permission_classes = [IsCustomer]


@extend_schema(tags=["Customer Dashboard"], summary="Customer dashboard")
class CustomerDashboardView(CustomerMixin, APIView):
    def get(self, request):
        user = request.user
        parcels = customer_parcels_qs(user)
        active = parcels.exclude(
            status__in=[Parcel.Status.DELIVERED, Parcel.Status.CANCELLED, Parcel.Status.RETURNED]
        ).count()
        cod_balance = (
            parcels.filter(status=Parcel.Status.DELIVERED).aggregate(total=Sum("cod_amount"))[
                "total"
            ]
            or Decimal("0")
        )
        monthly = list(
            parcels.annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(count=Count("id"))
            .order_by("-month")[:6]
        )
        return Response(
            {
                "success": True,
                "data": {
                    "active_parcels": active,
                    "delivered_parcels": parcels.filter(status=Parcel.Status.DELIVERED).count(),
                    "returned_parcels": parcels.filter(status=Parcel.Status.RETURNED).count(),
                    "pending_parcels": parcels.filter(status=Parcel.Status.PENDING).count(),
                    "cod_balance": str(cod_balance),
                    "monthly_summary": [
                        {
                            "month": row["month"].date().isoformat() if row["month"] else None,
                            "parcels": row["count"],
                        }
                        for row in monthly
                    ],
                },
                "error": None,
            }
        )


class CustomerProfileView(CustomerMixin, APIView):
    @extend_schema(tags=["Customer Profile"], responses={200: CustomerUserSerializer})
    def get(self, request):
        get_or_create_profile(request.user)
        return Response(
            {"success": True, "data": CustomerUserSerializer(request.user).data, "error": None}
        )

    @extend_schema(tags=["Customer Profile"], request=CustomerProfileUpdateSerializer)
    def patch(self, request):
        serializer = CustomerProfileUpdateSerializer(
            request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"success": True, "data": CustomerUserSerializer(request.user).data, "error": None}
        )


class CustomerBusinessView(CustomerMixin, APIView):
    @extend_schema(tags=["Customer Profile"], request=CustomerBusinessSerializer)
    def patch(self, request):
        profile = get_or_create_profile(request.user)
        serializer = CustomerBusinessSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {"success": True, "data": CustomerUserSerializer(request.user).data, "error": None}
        )


class CustomerChangePasswordView(CustomerMixin, APIView):
    @extend_schema(tags=["Customer Profile"], request=ChangePasswordSerializer)
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            raise ValidationError({"current_password": "Incorrect password."})
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"success": True, "data": {"message": "Password updated"}, "error": None})


@extend_schema_view(
    list=extend_schema(tags=["Customer Parcels"], summary="List my parcels"),
    retrieve=extend_schema(tags=["Customer Parcels"], summary="Parcel details / tracking"),
    create=extend_schema(tags=["Customer Parcels"], summary="Create parcel"),
    update=extend_schema(tags=["Customer Parcels"], summary="Update parcel"),
    partial_update=extend_schema(tags=["Customer Parcels"], summary="Patch parcel"),
)
class CustomerParcelViewSet(CustomerMixin, viewsets.ModelViewSet):
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        qs = customer_parcels_qs(self.request.user).prefetch_related("events")
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(tracking_number__icontains=search)
                | Q(recipient_name__icontains=search)
            )
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return CustomerParcelWriteSerializer
        return CustomerParcelSerializer

    def perform_create(self, serializer):
        from decimal import Decimal

        from apps.platform.services import quote_delivery

        user = self.request.user
        branch = user.branch or Branch.objects.filter(status=Branch.Status.ACTIVE).first()
        data = serializer.validated_data
        kwargs = {}
        if not data.get("delivery_charge") or Decimal(data.get("delivery_charge") or 0) == 0:
            quote = quote_delivery(
                weight_kg=data.get("weight_kg") or 0,
                area=data.get("recipient_area") or "",
                cod_amount=data.get("cod_amount") or 0,
            )
            kwargs["delivery_charge"] = Decimal(quote["delivery_charge"])
        parcel = serializer.save(
            tracking_number=generate_tracking_number(),
            sender=user,
            customer=user,
            branch=branch,
            status=Parcel.Status.PENDING,
            **kwargs,
        )
        ParcelEvent.objects.create(
            parcel=parcel,
            status=Parcel.Status.PENDING,
            note="Parcel created",
            created_by=user,
        )

    def perform_update(self, serializer):
        parcel = self.get_object()
        if parcel.status not in (Parcel.Status.PENDING, Parcel.Status.HOLD):
            raise ValidationError("Only pending or on-hold parcels can be edited.")
        serializer.save()
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Parcel updated by customer",
            created_by=self.request.user,
        )

    @extend_schema(tags=["Customer Parcels"], request=None)
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        parcel = self.get_object()
        if parcel.status in (Parcel.Status.DELIVERED, Parcel.Status.CANCELLED):
            raise ValidationError("Cannot cancel this parcel.")
        parcel.status = Parcel.Status.CANCELLED
        parcel.save(update_fields=["status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Cancelled by customer",
            created_by=request.user,
        )
        return Response(CustomerParcelSerializer(parcel).data)

    @extend_schema(tags=["Customer Parcels"], request=None)
    @action(detail=True, methods=["post"], url_path="duplicate")
    def duplicate(self, request, pk=None):
        source = self.get_object()
        branch = source.branch or request.user.branch
        parcel = Parcel.objects.create(
            tracking_number=generate_tracking_number(),
            sender=request.user,
            customer=request.user,
            branch=branch,
            recipient_name=source.recipient_name,
            recipient_phone=source.recipient_phone,
            recipient_alt_phone=source.recipient_alt_phone,
            recipient_address=source.recipient_address,
            recipient_area=source.recipient_area,
            recipient_landmark=source.recipient_landmark,
            weight_kg=source.weight_kg,
            product_type=source.product_type,
            description=source.description,
            declared_value=source.declared_value,
            cod_amount=source.cod_amount,
            delivery_instruction=source.delivery_instruction,
            notes=source.notes,
            status=Parcel.Status.PENDING,
        )
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note=f"Duplicated from {source.tracking_number}",
            created_by=request.user,
        )
        return Response(CustomerParcelSerializer(parcel).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    list=extend_schema(tags=["Customer Pickups"], summary="Pickup history"),
    create=extend_schema(tags=["Customer Pickups"], summary="Request pickup"),
)
class CustomerPickupViewSet(
    CustomerMixin,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = CustomerPickupSerializer

    def get_queryset(self):
        return Pickup.objects.filter(customer=self.request.user).order_by("-scheduled_at")

    def perform_create(self, serializer):
        user = self.request.user
        branch = user.branch or Branch.objects.filter(status=Branch.Status.ACTIVE).first()
        if not branch:
            raise ValidationError("No branch available for pickup.")
        serializer.save(
            branch=branch,
            customer=user,
            created_by=user,
            status=Pickup.Status.SCHEDULED,
        )

    @extend_schema(tags=["Customer Pickups"], request=None)
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel_pickup(self, request, pk=None):
        pickup = self.get_object()
        pickup.status = Pickup.Status.CANCELLED
        pickup.save(update_fields=["status", "updated_at"])
        return Response(CustomerPickupSerializer(pickup).data)

    @extend_schema(tags=["Customer Pickups"])
    @action(detail=True, methods=["post"], url_path="reschedule")
    def reschedule(self, request, pk=None):
        pickup = self.get_object()
        scheduled_at = request.data.get("scheduled_at")
        if not scheduled_at:
            raise ValidationError({"scheduled_at": "Required."})
        pickup.scheduled_at = scheduled_at
        pickup.status = Pickup.Status.RESCHEDULED
        pickup.save()
        return Response(CustomerPickupSerializer(pickup).data)


@extend_schema(tags=["Customer Payments"], summary="Payment overview")
class CustomerPaymentsView(CustomerMixin, APIView):
    def get(self, request):
        from apps.platform.models import Settlement
        from apps.platform.services import wallet_balance

        parcels = customer_parcels_qs(request.user)
        cod = parcels.filter(cod_amount__gt=0)
        settlements = Settlement.objects.filter(customer=request.user)[:20]
        return Response(
            {
                "success": True,
                "data": {
                    "cod_payments": str(
                        cod.filter(status=Parcel.Status.DELIVERED).aggregate(
                            total=Sum("cod_amount")
                        )["total"]
                        or 0
                    ),
                    "delivery_charges": str(
                        parcels.aggregate(total=Sum("delivery_charge"))["total"] or 0
                    ),
                    "wallet_balance": str(wallet_balance(request.user)),
                    "settlements": [
                        {
                            "id": s.id,
                            "amount": str(s.amount),
                            "status": s.status,
                            "reference": s.reference,
                            "paid_at": s.paid_at,
                            "created_at": s.created_at,
                        }
                        for s in settlements
                    ],
                    "cod_parcels": [
                        {
                            "tracking_number": p.tracking_number,
                            "cod_amount": str(p.cod_amount),
                            "status": p.status,
                        }
                        for p in cod.filter(status=Parcel.Status.DELIVERED)[:20]
                    ],
                },
                "error": None,
            }
        )


@extend_schema_view(
    list=extend_schema(tags=["Customer Support"], summary="List tickets"),
    create=extend_schema(tags=["Customer Support"], summary="Create ticket"),
)
class CustomerSupportViewSet(
    CustomerMixin,
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = SupportTicketSerializer

    def get_queryset(self):
        return SupportTicket.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@extend_schema(tags=["Customer Notifications"], summary="List notifications")
class CustomerNotificationsView(CustomerMixin, APIView):
    def get(self, request):
        qs = CustomerNotification.objects.filter(user=request.user)[:50]
        return Response(
            {
                "success": True,
                "data": CustomerNotificationSerializer(qs, many=True).data,
                "error": None,
            }
        )
