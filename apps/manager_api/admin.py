from django.contrib import admin

from apps.manager_api.models import Complaint, InventoryItem, Pickup


@admin.register(Pickup)
class PickupAdmin(admin.ModelAdmin):
    list_display = ("id", "branch", "status", "scheduled_at", "deliveryman")
    list_filter = ("status", "branch")


@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = ("subject", "complaint_type", "status", "branch", "created_at")
    list_filter = ("status", "complaint_type", "branch")


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ("parcel", "branch", "rack", "direction", "updated_at")
    list_filter = ("direction", "branch")
