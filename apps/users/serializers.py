from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.roles.models import Role
from apps.roles.serializers import RoleSerializer

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    branch_name = serializers.CharField(
        source="branch.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "branch",
            "branch_name",
            "phone",
            "is_active",
            "is_suspended",
            "date_joined",
            "last_login",
        )
        read_only_fields = (
            "id",
            "role",
            "branch_name",
            "date_joined",
            "last_login",
        )


class LoginSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role_code
        token["username"] = user.username
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user
        if user.is_suspended or not user.is_active:
            raise serializers.ValidationError("This account is suspended or inactive.")
        data["user"] = UserSerializer(user).data
        return data


class ManagedUserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role_code = serializers.ChoiceField(
        choices=Role.Code.choices,
        write_only=True,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
            "phone",
            "branch",
            "role_code",
            "is_active",
        )

    def create(self, validated_data):
        role_code = validated_data.pop("role_code")
        password = validated_data.pop("password")
        validate_password(password)
        role = Role.objects.get(code=role_code)
        user = User(**validated_data, role=role)
        user.set_password(password)
        user.save()
        return user


class ManagedUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "email",
            "first_name",
            "last_name",
            "phone",
            "branch",
            "is_active",
            "is_suspended",
        )


class ResetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(min_length=8)

    def validate_password(self, value):
        validate_password(value)
        return value
