from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.users.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username",
        "email",
        "role",
        "branch",
        "is_suspended",
        "is_active",
    )
    list_filter = ("role", "branch", "is_suspended", "is_active")
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Parcel Management",
            {"fields": ("role", "branch", "phone", "is_suspended")},
        ),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        (
            "Parcel Management",
            {"fields": ("role", "branch", "phone", "is_suspended")},
        ),
    )
    search_fields = ("username", "email", "phone")
    autocomplete_fields = ("role", "branch")
