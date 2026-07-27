from rest_framework import serializers

from apps.roles.models import Role


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = (
            "id",
            "code",
            "name",
            "description",
            "is_active",
        )
        read_only_fields = fields
