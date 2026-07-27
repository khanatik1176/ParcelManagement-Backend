from rest_framework import serializers

from apps.branches.models import Branch


class BranchSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(
        source="manager.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Branch
        fields = (
            "id",
            "name",
            "code",
            "address",
            "phone",
            "email",
            "coverage_area",
            "manager",
            "manager_name",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("created_at", "updated_at", "manager_name")
