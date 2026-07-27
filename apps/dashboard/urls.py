from django.urls import path

from apps.dashboard.views import SuperAdminDashboardView

urlpatterns = [
    path("superadmin/", SuperAdminDashboardView.as_view(), name="superadmin-dashboard"),
]
