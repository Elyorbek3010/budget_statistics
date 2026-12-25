"""Django admin configuration for Budget."""

from django.contrib import admin
from django.http import HttpRequest
from .models import Budget


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    """Admin configuration for monthly category budgets."""

    list_display = (
        "id",
        "owner_display",
        "currency_display",
        "category",
        "period_start",
        "amount",
        "is_active",
        "created_at",
    )
    list_filter = (
        "is_active",
        "period_start",
        "wallet_currency__currency",
    )
    search_fields = ("user__email", "category__name", "wallet_currency__currency")
    readonly_fields = ("id", "created_at", "updated_at")
    list_select_related = ("user", "wallet_currency", "category")

    @admin.display(description="Owner", ordering="user__email")
    def owner_display(self, obj: Budget) -> str:
        return obj.user.email

    @admin.display(description="Currency", ordering="wallet_currency__currency")
    def currency_display(self, obj: Budget) -> str:
        return obj.wallet_currency.currency

    def get_readonly_fields(
        self, request: HttpRequest, obj: Budget | None = None
    ) -> tuple[str, ...]:
        if obj is not None:
            return ("id", "user", "wallet_currency", "created_at", "updated_at")
        return ("id", "created_at", "updated_at")
