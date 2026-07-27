from django.contrib.auth import get_user_model
from django.db.models import Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.common.permissions import IsSuperAdmin
from apps.roles.models import Role
from apps.users.serializers import (
    LoginSerializer,
    ManagedUserCreateSerializer,
    ManagedUserUpdateSerializer,
    ResetPasswordSerializer,
    UserSerializer,
)

User = get_user_model()


@extend_schema_view(
    post=extend_schema(tags=["Auth"], summary="Login"),
)
class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            from apps.platform.services import log_audit

            username = request.data.get("username", "")
            user = User.objects.filter(username=username).first()
            log_audit(
                actor=user,
                action="LOGIN",
                summary=f"User {username} logged in",
                entity_type="User",
                entity_id=getattr(user, "id", ""),
                ip_address=request.META.get("REMOTE_ADDR"),
            )
        return response


@extend_schema_view(
    post=extend_schema(tags=["Auth"], summary="Refresh access token"),
)
class RefreshView(TokenRefreshView):
    permission_classes = [AllowAny]


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Auth"], summary="Current user", responses={200: UserSerializer})
    def get(self, request):
        return Response(
            {
                "success": True,
                "data": UserSerializer(request.user).data,
                "error": None,
            }
        )


class RoleScopedUserViewSet(viewsets.ModelViewSet):
    """SuperAdmin CRUD for a fixed role code (set on subclasses)."""

    permission_classes = [IsSuperAdmin]
    role_code: str = ""
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = (
            User.objects.filter(role__code=self.role_code)
            .select_related("role", "branch")
            .order_by("-date_joined")
        )
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(phone__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return ManagedUserCreateSerializer
        if self.action in ("update", "partial_update"):
            return ManagedUserUpdateSerializer
        return UserSerializer

    def create(self, request, *args, **kwargs):
        payload = request.data.copy()
        payload["role_code"] = self.role_code
        serializer = ManagedUserCreateSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=ResetPasswordSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["password"])
        user.save(update_fields=["password"])
        return Response({"success": True, "data": {"message": "Password reset"}, "error": None})

    @extend_schema(responses={200: UserSerializer})
    @action(detail=True, methods=["post"], url_path="suspend")
    def suspend(self, request, pk=None):
        user = self.get_object()
        user.is_suspended = True
        user.is_active = False
        user.save(update_fields=["is_suspended", "is_active"])
        return Response(UserSerializer(user).data)

    @extend_schema(responses={200: UserSerializer})
    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        user = self.get_object()
        user.is_suspended = False
        user.is_active = True
        user.save(update_fields=["is_suspended", "is_active"])
        return Response(UserSerializer(user).data)


@extend_schema_view(
    list=extend_schema(tags=["Managers"], summary="List managers"),
    retrieve=extend_schema(tags=["Managers"], summary="Get manager"),
    create=extend_schema(tags=["Managers"], summary="Create manager"),
    update=extend_schema(tags=["Managers"], summary="Update manager"),
    partial_update=extend_schema(tags=["Managers"], summary="Patch manager"),
    destroy=extend_schema(tags=["Managers"], summary="Delete manager"),
)
class ManagerViewSet(RoleScopedUserViewSet):
    role_code = Role.Code.MANAGER


@extend_schema_view(
    list=extend_schema(tags=["Deliverymen"], summary="List deliverymen"),
    retrieve=extend_schema(tags=["Deliverymen"], summary="Get deliveryman"),
    create=extend_schema(tags=["Deliverymen"], summary="Create deliveryman"),
    update=extend_schema(tags=["Deliverymen"], summary="Update deliveryman"),
    partial_update=extend_schema(tags=["Deliverymen"], summary="Patch deliveryman"),
    destroy=extend_schema(tags=["Deliverymen"], summary="Delete deliveryman"),
)
class DeliverymanViewSet(RoleScopedUserViewSet):
    role_code = Role.Code.DELIVERY_MAN


@extend_schema_view(
    list=extend_schema(tags=["Customers"], summary="List customers"),
    retrieve=extend_schema(tags=["Customers"], summary="Get customer"),
    create=extend_schema(tags=["Customers"], summary="Create customer"),
    update=extend_schema(tags=["Customers"], summary="Update customer"),
    partial_update=extend_schema(tags=["Customers"], summary="Patch customer"),
    destroy=extend_schema(tags=["Customers"], summary="Delete customer"),
)
class CustomerViewSet(RoleScopedUserViewSet):
    role_code = Role.Code.CUSTOMER


@extend_schema_view(
    list=extend_schema(tags=["Receivers"], summary="List receivers"),
    retrieve=extend_schema(tags=["Receivers"], summary="Get receiver"),
    create=extend_schema(tags=["Receivers"], summary="Create receiver"),
    update=extend_schema(tags=["Receivers"], summary="Update receiver"),
    partial_update=extend_schema(tags=["Receivers"], summary="Patch receiver"),
    destroy=extend_schema(tags=["Receivers"], summary="Delete receiver"),
)
class ReceiverViewSet(RoleScopedUserViewSet):
    role_code = Role.Code.RECEIVER
