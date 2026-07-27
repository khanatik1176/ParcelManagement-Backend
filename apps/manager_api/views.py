import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsManager, resolve_manager_branch
from apps.manager_api.models import Complaint, InventoryItem, Pickup
from apps.manager_api.serializers import (
    AssignDeliverymanSerializer,
    BulkAssignSerializer,
    ComplaintSerializer,
    InventoryItemSerializer,
    ManagerCustomerCreateSerializer,
    ManagerCustomerSerializer,
    ManagerDeliverymanSerializer,
    ManagerParcelSerializer,
    ManagerParcelWriteSerializer,
    PickupSerializer,
)
from apps.parcels.models import Parcel, ParcelEvent
from apps.roles.models import Role

User = get_user_model()


def require_branch(user):
    branch = resolve_manager_branch(user)
    if not branch:
        raise PermissionDenied("Manager is not assigned to a branch.")
    return branch


def generate_tracking_number() -> str:
    return f"PM{timezone.now().strftime('%y%m%d')}{uuid.uuid4().hex[:8].upper()}"


class ManagerBranchMixin:
    permission_classes = [IsManager]

    def get_branch(self):
        return require_branch(self.request.user)


@extend_schema(tags=["Manager Dashboard"], summary="Manager branch dashboard")
class ManagerDashboardView(ManagerBranchMixin, APIView):
    def get(self, request):
        branch = self.get_branch()
        today = timezone.localdate()
        parcels = Parcel.objects.filter(branch=branch, is_deleted=False)

        deliverymen = User.objects.filter(
            role__code=Role.Code.DELIVERY_MAN,
            branch=branch,
            is_active=True,
        )
        performance = []
        for dm in deliverymen:
            dm_parcels = parcels.filter(deliveryman=dm)
            performance.append(
                {
                    "id": dm.id,
                    "username": dm.username,
                    "assigned": dm_parcels.count(),
                    "delivered": dm_parcels.filter(status=Parcel.Status.DELIVERED).count(),
                    "failed": dm_parcels.filter(status=Parcel.Status.FAILED).count(),
                }
            )

        income = (
            parcels.filter(created_at__date=today).aggregate(total=Sum("delivery_charge"))[
                "total"
            ]
            or Decimal("0")
        )

        data = {
            "branch": {
                "id": branch.id,
                "name": branch.name,
                "code": branch.code,
            },
            "parcels": {
                "today": parcels.filter(created_at__date=today).count(),
                "pending_pickup": parcels.filter(status=Parcel.Status.PENDING).count(),
                "pending_delivery": parcels.filter(
                    status__in=[
                        Parcel.Status.ASSIGNED,
                        Parcel.Status.IN_TRANSIT,
                        Parcel.Status.OUT_FOR_DELIVERY,
                    ]
                ).count(),
                "delivered": parcels.filter(status=Parcel.Status.DELIVERED).count(),
                "returned": parcels.filter(status=Parcel.Status.RETURNED).count(),
                "failed": parcels.filter(status=Parcel.Status.FAILED).count(),
            },
            "today_income": str(income),
            "deliverymen_performance": performance,
        }
        return Response({"success": True, "data": data, "error": None})


@extend_schema_view(
    list=extend_schema(tags=["Manager Parcels"], summary="List branch parcels"),
    retrieve=extend_schema(tags=["Manager Parcels"], summary="Get parcel / tracking"),
    create=extend_schema(tags=["Manager Parcels"], summary="Create parcel"),
    update=extend_schema(tags=["Manager Parcels"], summary="Update parcel"),
    partial_update=extend_schema(tags=["Manager Parcels"], summary="Patch parcel"),
)
class ManagerParcelViewSet(
    ManagerBranchMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Managers can manage branch parcels but cannot permanently delete."""

    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        branch = self.get_branch()
        qs = (
            Parcel.objects.filter(branch=branch, is_deleted=False)
            .select_related("sender", "customer", "deliveryman", "manager")
            .prefetch_related("events")
        )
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
        deliveryman = self.request.query_params.get("deliveryman")
        if deliveryman:
            qs = qs.filter(deliveryman_id=deliveryman)
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ManagerParcelWriteSerializer
        return ManagerParcelSerializer

    def perform_create(self, serializer):
        from decimal import Decimal

        from apps.platform.services import quote_delivery

        branch = self.get_branch()
        deliveryman = serializer.validated_data.get("deliveryman")
        if deliveryman and (
            deliveryman.role_code != Role.Code.DELIVERY_MAN
            or deliveryman.branch_id != branch.id
        ):
            raise ValidationError({"deliveryman": "Must be a deliveryman in this branch."})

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
            sender=self.request.user,
            branch=branch,
            manager=self.request.user,
            status=serializer.validated_data.get("status") or Parcel.Status.PENDING,
            **kwargs,
        )
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Parcel created by manager",
            created_by=self.request.user,
        )

    def perform_update(self, serializer):
        branch = self.get_branch()
        deliveryman = serializer.validated_data.get("deliveryman")
        if deliveryman and (
            deliveryman.role_code != Role.Code.DELIVERY_MAN
            or deliveryman.branch_id != branch.id
        ):
            raise ValidationError({"deliveryman": "Must be a deliveryman in this branch."})
        parcel = serializer.save()
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Parcel updated by manager",
            created_by=self.request.user,
        )

    @extend_schema(tags=["Manager Parcels"], request=None, responses={200: ManagerParcelSerializer})
    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        parcel = self.get_object()
        parcel.status = Parcel.Status.CANCELLED
        parcel.save(update_fields=["status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note="Cancelled by manager",
            created_by=request.user,
        )
        return Response(ManagerParcelSerializer(parcel).data)

    @extend_schema(
        tags=["Manager Parcels"],
        request=AssignDeliverymanSerializer,
        responses={200: ManagerParcelSerializer},
    )
    @action(detail=True, methods=["post"], url_path="assign-deliveryman")
    def assign_deliveryman(self, request, pk=None):
        parcel = self.get_object()
        branch = self.get_branch()
        serializer = AssignDeliverymanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deliveryman = User.objects.filter(
            pk=serializer.validated_data["deliveryman_id"],
            role__code=Role.Code.DELIVERY_MAN,
            branch=branch,
            is_active=True,
        ).first()
        if not deliveryman:
            raise ValidationError({"deliveryman_id": "Invalid deliveryman for this branch."})

        parcel.deliveryman = deliveryman
        if parcel.status in (Parcel.Status.PENDING, Parcel.Status.CANCELLED):
            parcel.status = Parcel.Status.ASSIGNED
        parcel.save(update_fields=["deliveryman", "status", "updated_at"])
        ParcelEvent.objects.create(
            parcel=parcel,
            status=parcel.status,
            note=serializer.validated_data.get("note")
            or f"Assigned to {deliveryman.username}",
            created_by=request.user,
        )
        return Response(ManagerParcelSerializer(parcel).data)

    @extend_schema(
        tags=["Manager Assignments"],
        request=BulkAssignSerializer,
        responses={200: dict},
    )
    @action(detail=False, methods=["post"], url_path="bulk-assign")
    def bulk_assign(self, request):
        branch = self.get_branch()
        serializer = BulkAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deliveryman = User.objects.filter(
            pk=serializer.validated_data["deliveryman_id"],
            role__code=Role.Code.DELIVERY_MAN,
            branch=branch,
            is_active=True,
        ).first()
        if not deliveryman:
            raise ValidationError({"deliveryman_id": "Invalid deliveryman for this branch."})

        parcels = Parcel.objects.filter(
            branch=branch,
            is_deleted=False,
            id__in=serializer.validated_data["parcel_ids"],
        )
        updated = 0
        for parcel in parcels:
            parcel.deliveryman = deliveryman
            parcel.status = Parcel.Status.ASSIGNED
            parcel.save(update_fields=["deliveryman", "status", "updated_at"])
            ParcelEvent.objects.create(
                parcel=parcel,
                status=parcel.status,
                note=f"Bulk assigned to {deliveryman.username}",
                created_by=request.user,
            )
            updated += 1
        return Response(
            {"success": True, "data": {"updated": updated}, "error": None}
        )

    @extend_schema(tags=["Manager Assignments"], request=None, responses={200: dict})
    @action(detail=False, methods=["post"], url_path="auto-assign")
    def auto_assign(self, request):
        """Assign unassigned pending parcels round-robin to active deliverymen."""
        branch = self.get_branch()
        deliverymen = list(
            User.objects.filter(
                role__code=Role.Code.DELIVERY_MAN,
                branch=branch,
                is_active=True,
            ).order_by("id")
        )
        if not deliverymen:
            raise ValidationError("No active deliverymen in this branch.")

        pending = list(
            Parcel.objects.filter(
                branch=branch,
                is_deleted=False,
                deliveryman__isnull=True,
                status=Parcel.Status.PENDING,
            ).order_by("created_at")
        )
        updated = 0
        for index, parcel in enumerate(pending):
            deliveryman = deliverymen[index % len(deliverymen)]
            parcel.deliveryman = deliveryman
            parcel.status = Parcel.Status.ASSIGNED
            parcel.save(update_fields=["deliveryman", "status", "updated_at"])
            ParcelEvent.objects.create(
                parcel=parcel,
                status=parcel.status,
                note=f"Auto-assigned to {deliveryman.username}",
                created_by=request.user,
            )
            updated += 1
        return Response(
            {"success": True, "data": {"updated": updated}, "error": None}
        )


@extend_schema(tags=["Manager Monitoring"], summary="Delivery monitoring board")
class ManagerMonitoringView(ManagerBranchMixin, APIView):
    def get(self, request):
        branch = self.get_branch()
        parcels = Parcel.objects.filter(branch=branch, is_deleted=False).select_related(
            "deliveryman"
        )

        def serialize(qs):
            return ManagerParcelSerializer(qs[:50], many=True).data

        return Response(
            {
                "success": True,
                "data": {
                    "current_deliveries": serialize(
                        parcels.filter(
                            status__in=[
                                Parcel.Status.IN_TRANSIT,
                                Parcel.Status.OUT_FOR_DELIVERY,
                            ]
                        )
                    ),
                    "pending_deliveries": serialize(
                        parcels.filter(
                            status__in=[Parcel.Status.PENDING, Parcel.Status.ASSIGNED]
                        )
                    ),
                    "failed_deliveries": serialize(
                        parcels.filter(status=Parcel.Status.FAILED)
                    ),
                    "return_parcels": serialize(
                        parcels.filter(status=Parcel.Status.RETURNED)
                    ),
                },
                "error": None,
            }
        )


@extend_schema_view(
    list=extend_schema(tags=["Manager Customers"], summary="List branch customers"),
    retrieve=extend_schema(tags=["Manager Customers"], summary="Get customer"),
    create=extend_schema(tags=["Manager Customers"], summary="Register customer"),
    update=extend_schema(tags=["Manager Customers"], summary="Update customer"),
    partial_update=extend_schema(tags=["Manager Customers"], summary="Patch customer"),
)
class ManagerCustomerViewSet(
    ManagerBranchMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Managers can register/update customers but cannot delete them."""

    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        branch = self.get_branch()
        qs = User.objects.filter(
            role__code=Role.Code.CUSTOMER,
            branch=branch,
        ).select_related("role")
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
            )
        return qs.order_by("-date_joined")

    def get_serializer_class(self):
        if self.action == "create":
            return ManagerCustomerCreateSerializer
        return ManagerCustomerSerializer

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["branch"] = self.get_branch()
        return ctx

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            ManagerCustomerSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(tags=["Manager Customers"], responses={200: ManagerParcelSerializer(many=True)})
    @action(detail=True, methods=["get"], url_path="parcels")
    def parcels(self, request, pk=None):
        customer = self.get_object()
        branch = self.get_branch()
        parcels = Parcel.objects.filter(
            branch=branch,
            is_deleted=False,
        ).filter(Q(customer=customer) | Q(sender=customer))
        return Response(ManagerParcelSerializer(parcels, many=True).data)


@extend_schema(tags=["Manager Deliverymen"], summary="List branch deliverymen")
class ManagerDeliverymanListView(ManagerBranchMixin, APIView):
    def get(self, request):
        branch = self.get_branch()
        qs = User.objects.filter(
            role__code=Role.Code.DELIVERY_MAN,
            branch=branch,
        ).order_by("username")
        return Response(ManagerDeliverymanSerializer(qs, many=True).data)


@extend_schema_view(
    list=extend_schema(tags=["Manager Pickups"], summary="List pickups"),
    retrieve=extend_schema(tags=["Manager Pickups"], summary="Get pickup"),
    create=extend_schema(tags=["Manager Pickups"], summary="Schedule pickup"),
    update=extend_schema(tags=["Manager Pickups"], summary="Update pickup"),
    partial_update=extend_schema(tags=["Manager Pickups"], summary="Patch pickup"),
)
class ManagerPickupViewSet(ManagerBranchMixin, viewsets.ModelViewSet):
    serializer_class = PickupSerializer
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        return (
            Pickup.objects.filter(branch=self.get_branch())
            .select_related("customer", "deliveryman", "parcel")
            .all()
        )

    def perform_create(self, serializer):
        serializer.save(branch=self.get_branch(), created_by=self.request.user)

    @extend_schema(tags=["Manager Pickups"], request=AssignDeliverymanSerializer)
    @action(detail=True, methods=["post"], url_path="assign")
    def assign(self, request, pk=None):
        pickup = self.get_object()
        branch = self.get_branch()
        serializer = AssignDeliverymanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deliveryman = User.objects.filter(
            pk=serializer.validated_data["deliveryman_id"],
            role__code=Role.Code.DELIVERY_MAN,
            branch=branch,
        ).first()
        if not deliveryman:
            raise ValidationError({"deliveryman_id": "Invalid deliveryman."})
        pickup.deliveryman = deliveryman
        pickup.status = Pickup.Status.ASSIGNED
        pickup.save(update_fields=["deliveryman", "status", "updated_at"])
        return Response(PickupSerializer(pickup).data)

    @extend_schema(tags=["Manager Pickups"])
    @action(detail=True, methods=["post"], url_path="reschedule")
    def reschedule(self, request, pk=None):
        pickup = self.get_object()
        scheduled_at = request.data.get("scheduled_at")
        if not scheduled_at:
            raise ValidationError({"scheduled_at": "Required."})
        pickup.scheduled_at = scheduled_at
        pickup.status = Pickup.Status.RESCHEDULED
        if request.data.get("notes"):
            pickup.notes = request.data["notes"]
        pickup.save()
        return Response(PickupSerializer(pickup).data)


@extend_schema(tags=["Manager COD"], summary="Branch COD overview")
class ManagerCODView(ManagerBranchMixin, APIView):
    def get(self, request):
        branch = self.get_branch()
        parcels = Parcel.objects.filter(
            branch=branch,
            is_deleted=False,
            cod_amount__gt=0,
        ).select_related("deliveryman", "customer")
        collected = parcels.filter(status=Parcel.Status.DELIVERED)
        pending = parcels.exclude(
            status__in=[Parcel.Status.DELIVERED, Parcel.Status.CANCELLED]
        )
        return Response(
            {
                "success": True,
                "data": {
                    "collected_total": str(
                        collected.aggregate(total=Sum("cod_amount"))["total"]
                        or Decimal("0")
                    ),
                    "pending_total": str(
                        pending.aggregate(total=Sum("cod_amount"))["total"]
                        or Decimal("0")
                    ),
                    "collected": ManagerParcelSerializer(collected[:50], many=True).data,
                    "pending": ManagerParcelSerializer(pending[:50], many=True).data,
                },
                "error": None,
            }
        )


@extend_schema_view(
    list=extend_schema(tags=["Manager Complaints"], summary="List complaints"),
    retrieve=extend_schema(tags=["Manager Complaints"], summary="Get complaint"),
    create=extend_schema(tags=["Manager Complaints"], summary="Receive complaint"),
    update=extend_schema(tags=["Manager Complaints"], summary="Update complaint"),
    partial_update=extend_schema(tags=["Manager Complaints"], summary="Patch complaint"),
)
class ManagerComplaintViewSet(ManagerBranchMixin, viewsets.ModelViewSet):
    serializer_class = ComplaintSerializer
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        return Complaint.objects.filter(branch=self.get_branch()).select_related(
            "customer", "parcel"
        )

    def perform_create(self, serializer):
        serializer.save(branch=self.get_branch(), created_by=self.request.user)

    @extend_schema(tags=["Manager Complaints"])
    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request, pk=None):
        complaint = self.get_object()
        complaint.status = Complaint.Status.RESOLVED
        complaint.resolution_note = request.data.get("resolution_note", "")
        complaint.save(update_fields=["status", "resolution_note", "updated_at"])
        return Response(ComplaintSerializer(complaint).data)

    @extend_schema(tags=["Manager Complaints"])
    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None):
        complaint = self.get_object()
        complaint.status = Complaint.Status.CLOSED
        complaint.save(update_fields=["status", "updated_at"])
        return Response(ComplaintSerializer(complaint).data)


@extend_schema_view(
    list=extend_schema(tags=["Manager Inventory"], summary="List inventory"),
    create=extend_schema(tags=["Manager Inventory"], summary="Create inventory record"),
    update=extend_schema(tags=["Manager Inventory"], summary="Update inventory"),
    partial_update=extend_schema(tags=["Manager Inventory"], summary="Patch inventory"),
    retrieve=extend_schema(tags=["Manager Inventory"], summary="Get inventory item"),
)
class ManagerInventoryViewSet(ManagerBranchMixin, viewsets.ModelViewSet):
    serializer_class = InventoryItemSerializer
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        branch = self.get_branch()
        qs = InventoryItem.objects.filter(branch=branch).select_related("parcel")
        direction = self.request.query_params.get("direction")
        if direction:
            qs = qs.filter(direction=direction)
        return qs

    def perform_create(self, serializer):
        branch = self.get_branch()
        parcel = serializer.validated_data["parcel"]
        if parcel.branch_id != branch.id:
            raise ValidationError({"parcel": "Parcel must belong to this branch."})
        serializer.save(branch=branch)


@extend_schema(tags=["Manager Reports"], summary="Branch reports summary")
class ManagerReportsView(ManagerBranchMixin, APIView):
    def get(self, request):
        branch = self.get_branch()
        parcels = Parcel.objects.filter(branch=branch, is_deleted=False)
        by_status = list(
            parcels.values("status").annotate(count=Count("id")).order_by("status")
        )
        revenue = parcels.aggregate(total=Sum("delivery_charge"))["total"] or Decimal("0")
        deliverymen = (
            parcels.exclude(deliveryman=None)
            .values("deliveryman__username")
            .annotate(
                total=Count("id"),
                delivered=Count("id", filter=Q(status=Parcel.Status.DELIVERED)),
            )
            .order_by("-total")
        )
        customers = (
            parcels.exclude(customer=None)
            .values("customer__username")
            .annotate(parcels=Count("id"))
            .order_by("-parcels")[:20]
        )
        return Response(
            {
                "success": True,
                "data": {
                    "delivery_report": by_status,
                    "revenue_report": {"total_revenue": str(revenue)},
                    "deliveryman_report": list(deliverymen),
                    "customer_report": list(customers),
                },
                "error": None,
            }
        )
