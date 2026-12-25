"""Django admin configuration for Transaction."""

from django.contrib import admin
from django.http import HttpRequest
from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    """Admin configuration for Transaction with ownership and currency locked."""

    list_display = (
        "id",
        "owner_display",
        "transaction_type",
        "currency_display",
        "amount",
        "category",
        "transaction_date",
        "is_voided",
    )
    list_filter = (
        "transaction_type",
        "income_classification",
        "is_voided",
        "wallet_currency__currency",
        "transaction_date",
    )
    search_fields = ("description", "user__email", "category__name")
    readonly_fields = ("id", "voided_at", "created_at", "updated_at")
    list_select_related = ("user", "wallet_currency", "category")

    @admin.display(description="Owner", ordering="user__email")
    def owner_display(self, obj: Transaction) -> str:
        return obj.user.email

    @admin.display(description="Currency", ordering="wallet_currency__currency")
    def currency_display(self, obj: Transaction) -> str:
        return obj.wallet_currency.currency

    def get_readonly_fields(
        self, request: HttpRequest, obj: Transaction | None = None
    ) -> tuple[str, ...]:
        if obj is not None:
            return (
                "id",
                "user",
                "wallet_currency",
                "voided_at",
                "created_at",
                "updated_at",
            )
        return ("id", "voided_at", "created_at", "updated_at")
