from django.contrib import admin

from apps.receiver_api.models import DeliveryFeedback, ReceiverNotification


@admin.register(ReceiverNotification)
class ReceiverNotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "is_read", "created_at")
    list_filter = ("is_read",)


@admin.register(DeliveryFeedback)
class DeliveryFeedbackAdmin(admin.ModelAdmin):
    list_display = ("parcel", "receiver", "rating", "created_at")
