from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.common.views import health_check

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health"),
    path("api/auth/", include("apps.users.urls")),
    path("api/users/", include("apps.users.management_urls")),
    path("api/roles/", include("apps.roles.urls")),
    path("api/branches/", include("apps.branches.urls")),
    path("api/parcels/", include("apps.parcels.urls")),
    path("api/dashboard/", include("apps.dashboard.urls")),
    path("api/manager/", include("apps.manager_api.urls")),
    path("api/customer/", include("apps.customer_api.urls")),
    path("api/deliveryman/", include("apps.deliveryman_api.urls")),
    path("api/receiver/", include("apps.receiver_api.urls")),
    path("api/platform/", include("apps.platform.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]
