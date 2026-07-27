from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.deliveryman_api.views import (
    DeliverymanAttendanceView,
    DeliverymanChangePasswordView,
    DeliverymanCODSummaryView,
    DeliverymanDashboardView,
    DeliverymanEarningsView,
    DeliverymanParcelViewSet,
    DeliverymanProfileView,
    DeliverymanRouteView,
    DeliverymanVehicleView,
)

router = DefaultRouter()
router.register("parcels", DeliverymanParcelViewSet, basename="deliveryman-parcel")

urlpatterns = [
    path("dashboard/", DeliverymanDashboardView.as_view(), name="deliveryman-dashboard"),
    path("profile/", DeliverymanProfileView.as_view(), name="deliveryman-profile"),
    path("profile/vehicle/", DeliverymanVehicleView.as_view(), name="deliveryman-vehicle"),
    path(
        "profile/change-password/",
        DeliverymanChangePasswordView.as_view(),
        name="deliveryman-change-password",
    ),
    path("route/", DeliverymanRouteView.as_view(), name="deliveryman-route"),
    path("cod/", DeliverymanCODSummaryView.as_view(), name="deliveryman-cod"),
    path("earnings/", DeliverymanEarningsView.as_view(), name="deliveryman-earnings"),
    path("attendance/", DeliverymanAttendanceView.as_view(), name="deliveryman-attendance"),
    path("", include(router.urls)),
]
