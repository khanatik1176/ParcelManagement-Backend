from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.customer_api.views import (
    CustomerBusinessView,
    CustomerChangePasswordView,
    CustomerDashboardView,
    CustomerNotificationsView,
    CustomerParcelViewSet,
    CustomerPaymentsView,
    CustomerPickupViewSet,
    CustomerProfileView,
    CustomerSupportViewSet,
)

router = DefaultRouter()
router.register("parcels", CustomerParcelViewSet, basename="customer-parcel")
router.register("pickups", CustomerPickupViewSet, basename="customer-pickup")
router.register("support", CustomerSupportViewSet, basename="customer-support")

urlpatterns = [
    path("dashboard/", CustomerDashboardView.as_view(), name="customer-dashboard"),
    path("profile/", CustomerProfileView.as_view(), name="customer-profile"),
    path("profile/business/", CustomerBusinessView.as_view(), name="customer-business"),
    path(
        "profile/change-password/",
        CustomerChangePasswordView.as_view(),
        name="customer-change-password",
    ),
    path("payments/", CustomerPaymentsView.as_view(), name="customer-payments"),
    path("notifications/", CustomerNotificationsView.as_view(), name="customer-notifications"),
    path("", include(router.urls)),
]
