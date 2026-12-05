"""Root URL configuration for DebugForge API."""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def healthcheck(_request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", healthcheck, name="healthcheck"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.catalog.urls")),
    path("api/v1/", include("apps.curriculum.urls")),
    path("api/v1/", include("apps.curriculum.admin_urls")),
    path("api/v1/", include("apps.progression.urls")),
    path("api/v1/", include("apps.gamification.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.projectbank.admin_urls")),
    path("api/v1/", include("apps.llmcases.admin_urls")),
    path("api/v1/", include("apps.attempts.urls")),
    path("api/v1/", include("apps.evaluation.urls")),
    path("api/v1/", include("apps.adminops.urls")),
]
