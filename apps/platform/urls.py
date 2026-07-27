from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.platform.public_views import PublicQuoteView, PublicTrackView
from apps.platform.views import (
    AuditLogViewSet,
    BackupJobViewSet,
    FinanceOverviewView,
    NotificationTemplateViewSet,
    PricingRuleViewSet,
    RefundViewSet,
    ReportsView,
    RoleAdminViewSet,
    SettlementViewSet,
    SystemSettingsView,
    WalletLedgerViewSet,
)

router = DefaultRouter()
router.register("pricing", PricingRuleViewSet, basename="pricing")
router.register("settlements", SettlementViewSet, basename="settlement")
router.register("refunds", RefundViewSet, basename="refund")
router.register("wallet", WalletLedgerViewSet, basename="wallet")
router.register("notification-templates", NotificationTemplateViewSet, basename="notif-template")
router.register("roles", RoleAdminViewSet, basename="platform-role")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
router.register("backups", BackupJobViewSet, basename="backup")

urlpatterns = [
    path("public/quote/", PublicQuoteView.as_view(), name="public-quote"),
    path("public/track/", PublicTrackView.as_view(), name="public-track"),
    path("finance/", FinanceOverviewView.as_view(), name="finance-overview"),
    path("reports/", ReportsView.as_view(), name="admin-reports"),
    path("settings/", SystemSettingsView.as_view(), name="system-settings"),
    path("", include(router.urls)),
]
