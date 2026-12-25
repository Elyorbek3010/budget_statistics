"""URL routes for category endpoints."""

from django.urls import path
from .views import CategoryDetailView, CategoryListCreateView

app_name = "categories"

urlpatterns = [
    path(
        "categories/",
        CategoryListCreateView.as_view(),
        name="category-list-create",
    ),
    path(
        "categories/<uuid:category_id>/",
        CategoryDetailView.as_view(),
        name="category-detail",
    ),
]
