from rest_framework.routers import DefaultRouter

from apps.parcels.views import ParcelViewSet

router = DefaultRouter()
router.register("", ParcelViewSet, basename="parcel")

urlpatterns = router.urls
