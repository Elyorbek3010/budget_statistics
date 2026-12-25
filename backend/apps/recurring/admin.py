"""Django admin registration for recurring rules and executions."""

from django.contrib import admin

from .models import RecurringExecution, RecurringRule


@admin.register(RecurringRule)
class RecurringRuleAdmin(admin.ModelAdmin):
    """Admin view for recurring rules."""

    list_display = (
        "id",
        "user",
        "transaction_type",
        "amount",
        "wallet_currency",
        "frequency",
        "status",
        "next_run_at",
        "last_run_at",
    )
    list_filter = ("status", "transaction_type", "frequency")
    search_fields = ("user__email", "description", "category__name")
    readonly_fields = (
        "id",
        "next_run_at",
        "last_run_at",
        "last_error_code",
        "created_at",
        "updated_at",
    )


@admin.register(RecurringExecution)
class RecurringExecutionAdmin(admin.ModelAdmin):
    """Admin view for recurring executions."""

    list_display = (
        "id",
        "recurring_rule",
        "scheduled_for",
        "status",
        "error_code",
        "transaction",
        "executed_at",
    )
    list_filter = ("status",)
    search_fields = ("recurring_rule__user__email", "error_code")
    readonly_fields = (
        "id",
        "recurring_rule",
        "scheduled_for",
        "transaction",
        "status",
        "error_code",
        "executed_at",
        "created_at",
    )
