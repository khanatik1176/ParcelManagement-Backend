from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets

from apps.branches.models import Branch
from apps.branches.serializers import BranchSerializer
from apps.common.permissions import IsSuperAdmin


@extend_schema_view(
    list=extend_schema(tags=["Branches"], summary="List branches"),
    retrieve=extend_schema(tags=["Branches"], summary="Get branch"),
    create=extend_schema(tags=["Branches"], summary="Create branch"),
    update=extend_schema(tags=["Branches"], summary="Update branch"),
    partial_update=extend_schema(tags=["Branches"], summary="Patch branch"),
    destroy=extend_schema(tags=["Branches"], summary="Delete branch"),
)
class BranchViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSuperAdmin]
    serializer_class = BranchSerializer
    queryset = Branch.objects.select_related("manager").all()

    def get_queryset(self):
        qs = self.queryset
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = self.request.query_params.get("search")
        if search:
            from django.db.models import Q

            qs = qs.filter(
                Q(name__icontains=search)
                | Q(code__icontains=search)
                | Q(address__icontains=search)
                | Q(phone__icontains=search)
            )
        return qs
