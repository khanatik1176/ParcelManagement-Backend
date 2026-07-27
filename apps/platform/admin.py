from django.contrib import admin

from apps.platform.models import (
    AuditLog,
    BackupJob,
    NotificationTemplate,
    Permission,
    PricingRule,
    Refund,
    RolePermission,
    Settlement,
    SystemSettings,
    WalletLedger,
)

admin.site.register(PricingRule)
admin.site.register(Settlement)
admin.site.register(Refund)
admin.site.register(WalletLedger)
admin.site.register(NotificationTemplate)
admin.site.register(SystemSettings)
admin.site.register(Permission)
admin.site.register(RolePermission)
admin.site.register(AuditLog)
admin.site.register(BackupJob)
