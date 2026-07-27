from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.manager_api.views import (
    ManagerCODView,
    ManagerComplaintViewSet,
    ManagerCustomerViewSet,
    ManagerDashboardView,
    ManagerDeliverymanListView,
    ManagerInventoryViewSet,
    ManagerMonitoringView,
    ManagerParcelViewSet,
    ManagerPickupViewSet,
    ManagerReportsView,
)

router = DefaultRouter()
router.register("parcels", ManagerParcelViewSet, basename="manager-parcel")
router.register("customers", ManagerCustomerViewSet, basename="manager-customer")
router.register("pickups", ManagerPickupViewSet, basename="manager-pickup")
router.register("complaints", ManagerComplaintViewSet, basename="manager-complaint")
router.register("inventory", ManagerInventoryViewSet, basename="manager-inventory")

urlpatterns = [
    path("dashboard/", ManagerDashboardView.as_view(), name="manager-dashboard"),
    path("monitoring/", ManagerMonitoringView.as_view(), name="manager-monitoring"),
    path("deliverymen/", ManagerDeliverymanListView.as_view(), name="manager-deliverymen"),
    path("cod/", ManagerCODView.as_view(), name="manager-cod"),
    path("reports/", ManagerReportsView.as_view(), name="manager-reports"),
    path("", include(router.urls)),
]
