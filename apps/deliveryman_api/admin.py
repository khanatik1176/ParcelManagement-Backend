from django.contrib import admin

from apps.deliveryman_api.models import (
    Attendance,
    CODCollection,
    DeliveryProof,
    DeliverymanProfile,
    ParcelAssignment,
)


@admin.register(DeliverymanProfile)
class DeliverymanProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "vehicle_type", "vehicle_number")


@admin.register(ParcelAssignment)
class ParcelAssignmentAdmin(admin.ModelAdmin):
    list_display = ("parcel", "deliveryman", "status", "updated_at")
    list_filter = ("status",)


@admin.register(CODCollection)
class CODCollectionAdmin(admin.ModelAdmin):
    list_display = ("parcel", "deliveryman", "amount_received", "collected_at")


@admin.register(DeliveryProof)
class DeliveryProofAdmin(admin.ModelAdmin):
    list_display = ("parcel", "deliveryman", "otp_verified", "created_at")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("deliveryman", "check_in", "check_out")
