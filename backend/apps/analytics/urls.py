"""URL routes for analytics endpoints."""

from django.urls import path
from .views import (
    AnalyticsCategoriesView,
    AnalyticsComparisonView,
    AnalyticsOverviewView,
    AnalyticsTrendsView,
)

app_name = "analytics"

urlpatterns = [
    path(
        "analytics/overview/",
        AnalyticsOverviewView.as_view(),
        name="analytics-overview",
    ),
    path(
        "analytics/trends/",
        AnalyticsTrendsView.as_view(),
        name="analytics-trends",
    ),
    path(
        "analytics/categories/",
        AnalyticsCategoriesView.as_view(),
        name="analytics-categories",
    ),
    path(
        "analytics/comparison/",
        AnalyticsComparisonView.as_view(),
        name="analytics-comparison",
    ),
]
