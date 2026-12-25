"""Django admin configuration for SavingsGoal and SavingsGoalEntry."""

from django.contrib import admin
from django.http import HttpRequest
from .models import SavingsGoal, SavingsGoalEntry


@admin.register(SavingsGoal)
class SavingsGoalAdmin(admin.ModelAdmin):
    """Admin configuration for SavingsGoal."""

    list_display = (
        "id",
        "name",
        "owner_display",
        "currency_display",
        "target_amount",
        "target_date",
        "is_archived",
        "created_at",
    )
    list_filter = ("is_archived", "wallet_currency__currency", "target_date")
    search_fields = ("name", "user__email", "wallet_currency__currency")
    readonly_fields = ("id", "created_at", "updated_at")
    list_select_related = ("user", "wallet_currency")

    @admin.display(description="Owner", ordering="user__email")
    def owner_display(self, obj: SavingsGoal) -> str:
        return obj.user.email

    @admin.display(description="Currency", ordering="wallet_currency__currency")
    def currency_display(self, obj: SavingsGoal) -> str:
        return obj.wallet_currency.currency

    def get_readonly_fields(
        self, request: HttpRequest, obj: SavingsGoal | None = None
    ) -> tuple[str, ...]:
        if obj is not None:
            return ("id", "user", "wallet_currency", "created_at", "updated_at")
        return ("id", "created_at", "updated_at")


@admin.register(SavingsGoalEntry)
class SavingsGoalEntryAdmin(admin.ModelAdmin):
    """Admin configuration for SavingsGoalEntry."""

    list_display = (
        "id",
        "savings_goal",
        "entry_type",
        "amount",
        "entry_date",
        "is_voided",
        "created_at",
    )
    list_filter = ("entry_type", "is_voided", "entry_date")
    search_fields = ("savings_goal__name", "savings_goal__user__email", "description")
    readonly_fields = ("id", "voided_at", "created_at", "updated_at")
    list_select_related = ("savings_goal", "savings_goal__user")
