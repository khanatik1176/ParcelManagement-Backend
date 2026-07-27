from django.contrib import admin

from apps.parcels.models import Parcel, ParcelEvent


class ParcelEventInline(admin.TabularInline):
    model = ParcelEvent
    extra = 0
    readonly_fields = ("created_at",)


@admin.register(Parcel)
class ParcelAdmin(admin.ModelAdmin):
    list_display = (
        "tracking_number",
        "recipient_name",
        "status",
        "branch",
        "is_deleted",
        "created_at",
    )
    list_filter = ("status", "is_deleted", "branch")
    search_fields = ("tracking_number", "recipient_name", "recipient_phone")
    inlines = [ParcelEventInline]


@admin.register(ParcelEvent)
class ParcelEventAdmin(admin.ModelAdmin):
    list_display = ("parcel", "status", "created_by", "created_at")
    list_filter = ("status",)
