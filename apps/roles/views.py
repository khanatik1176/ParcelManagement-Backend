from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.permissions import AllowAny

from apps.roles.models import Role
from apps.roles.serializers import RoleSerializer


@extend_schema_view(
    get=extend_schema(
        tags=["Roles"],
        summary="List roles",
        description=(
            "Returns the system roles available for assignment: "
            "SuperAdmin, Manager (Branch Admin), Customer, and DeliveryMan."
        ),
        responses={200: RoleSerializer(many=True)},
    ),
)
class RoleListView(generics.ListAPIView):
    """Public catalog of assignable roles."""

    permission_classes = [AllowAny]
    serializer_class = RoleSerializer
    queryset = Role.objects.filter(is_active=True)
    pagination_class = None
