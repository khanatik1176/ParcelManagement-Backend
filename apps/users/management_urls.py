from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.users.views import (
    CustomerViewSet,
    DeliverymanViewSet,
    ManagerViewSet,
    ReceiverViewSet,
)

router = DefaultRouter()
router.register("managers", ManagerViewSet, basename="manager")
router.register("deliverymen", DeliverymanViewSet, basename="deliveryman")
router.register("customers", CustomerViewSet, basename="customer")
router.register("receivers", ReceiverViewSet, basename="receiver")

urlpatterns = [
    path("", include(router.urls)),
]
