"""URL routes for savings goals and goal entries."""

from django.urls import path
from .views import (
    SavingsGoalDetailView,
    SavingsGoalEntryDetailView,
    SavingsGoalEntryListCreateView,
    SavingsGoalListCreateView,
)

app_name = "savings"

urlpatterns = [
    path(
        "savings-goals/",
        SavingsGoalListCreateView.as_view(),
        name="savings-goal-list-create",
    ),
    path(
        "savings-goals/<uuid:goal_id>/",
        SavingsGoalDetailView.as_view(),
        name="savings-goal-detail",
    ),
    path(
        "savings-goals/<uuid:goal_id>/entries/",
        SavingsGoalEntryListCreateView.as_view(),
        name="savings-goal-entry-list-create",
    ),
    path(
        "savings-goals/<uuid:goal_id>/entries/<uuid:entry_id>/",
        SavingsGoalEntryDetailView.as_view(),
        name="savings-goal-entry-detail",
    ),
]
