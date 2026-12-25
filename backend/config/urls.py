"""Root URL configuration for SALARYFLOW."""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.utils import extend_schema
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response


class HealthCheckSerializer(serializers.Serializer):
    """OpenAPI schema for health check response."""

    status = serializers.CharField()
    service = serializers.CharField()


@extend_schema(
    tags=["System"],
    summary="Health check",
    auth=[],
    responses={200: HealthCheckSerializer},
)
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(_request: Request) -> Response:
    """Simple health check endpoint."""
    return Response({"status": "ok", "service": "salaryflow-api"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.users.urls")),
    path("api/v1/", include("apps.wallets.urls")),
    path("api/v1/", include("apps.categories.urls")),
    path("api/v1/", include("apps.transactions.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.budgets.urls")),
    path("api/v1/", include("apps.savings.urls")),
    path("api/v1/", include("apps.recurring.urls")),
    path("api/v1/", include("apps.notifications.urls")),
    path("api/v1/health/", health_check, name="health-check"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path(
        "api/v1/redoc/",
        SpectacularRedocView.as_view(url_name="schema"),
        name="redoc",
    ),
]
