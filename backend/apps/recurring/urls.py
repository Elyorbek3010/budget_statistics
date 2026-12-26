"""URL routes for recurring transaction endpoints."""

from django.urls import path

from .views import (
    MonthlyFinancialSummaryView,
    RecurringExecutionListView,
    RecurringRuleCancelView,
    RecurringRuleConfirmView,
    RecurringRuleDetailView,
    RecurringRuleListCreateView,
    RecurringRulePauseView,
    RecurringRuleResumeView,
)

app_name = "recurring"

urlpatterns = [
    path(
        "recurring/monthly-summary/",
        MonthlyFinancialSummaryView.as_view(),
        name="monthly-financial-summary",
    ),
    path(
        "recurring/",
        RecurringRuleListCreateView.as_view(),
        name="recurring-list-create",
    ),
    path(
        "recurring/<uuid:rule_id>/",
        RecurringRuleDetailView.as_view(),
        name="recurring-detail",
    ),
    path(
        "recurring/<uuid:rule_id>/confirm/",
        RecurringRuleConfirmView.as_view(),
        name="recurring-confirm",
    ),
    path(
        "recurring/<uuid:rule_id>/pause/",
        RecurringRulePauseView.as_view(),
        name="recurring-pause",
    ),
    path(
        "recurring/<uuid:rule_id>/resume/",
        RecurringRuleResumeView.as_view(),
        name="recurring-resume",
    ),
    path(
        "recurring/<uuid:rule_id>/cancel/",
        RecurringRuleCancelView.as_view(),
        name="recurring-cancel",
    ),
    path(
        "recurring/<uuid:rule_id>/executions/",
        RecurringExecutionListView.as_view(),
        name="recurring-executions",
    ),
]
