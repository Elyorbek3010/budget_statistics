"""URL routes for budget endpoints."""

from django.urls import path
from .views import BudgetDetailView, BudgetListCreateView

app_name = "budgets"

urlpatterns = [
    path("budgets/", BudgetListCreateView.as_view(), name="budget-list-create"),
    path(
        "budgets/<uuid:budget_id>/",
        BudgetDetailView.as_view(),
        name="budget-detail",
    ),
]
