from django.contrib import admin

from apps.customer_api.models import CustomerNotification, CustomerProfile, SupportTicket


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "business_name", "updated_at")
    search_fields = ("user__username", "business_name")


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("subject", "user", "status", "created_at")
    list_filter = ("status",)


@admin.register(CustomerNotification)
class CustomerNotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "is_read", "created_at")
