from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.receiver_api.views import (
    ReceiverChangePasswordView,
    ReceiverDashboardView,
    ReceiverNotificationsView,
    ReceiverParcelViewSet,
    ReceiverProfileView,
    ReceiverTrackView,
)

router = DefaultRouter()
router.register("parcels", ReceiverParcelViewSet, basename="receiver-parcel")

urlpatterns = [
    path("dashboard/", ReceiverDashboardView.as_view(), name="receiver-dashboard"),
    path("profile/", ReceiverProfileView.as_view(), name="receiver-profile"),
    path(
        "profile/change-password/",
        ReceiverChangePasswordView.as_view(),
        name="receiver-change-password",
    ),
    path("track/", ReceiverTrackView.as_view(), name="receiver-track"),
    path("notifications/", ReceiverNotificationsView.as_view(), name="receiver-notifications"),
    path("", include(router.urls)),
]
