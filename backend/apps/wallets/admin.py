"""Django admin configuration for Wallet and WalletCurrency."""

from django.contrib import admin
from django.http import HttpRequest
from .models import Wallet, WalletCurrency


class WalletCurrencyInline(admin.TabularInline):
    """Inline view of currencies inside a wallet."""

    model = WalletCurrency
    extra = 0
    readonly_fields = ("id", "created_at", "updated_at")
    fields = (
        "id",
        "currency",
        "opening_balance",
        "is_active",
        "created_at",
        "updated_at",
    )


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    """Admin configuration for Wallet with ownership locked on edit."""

    list_display = ("id", "name", "user", "created_at", "updated_at")
    list_filter = ("created_at",)
    search_fields = ("name", "user__email")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = (WalletCurrencyInline,)

    def get_readonly_fields(
        self, request: HttpRequest, obj: Wallet | None = None
    ) -> tuple[str, ...]:
        if obj is not None:
            return ("id", "user", "created_at", "updated_at")
        return ("id", "created_at", "updated_at")


@admin.register(WalletCurrency)
class WalletCurrencyAdmin(admin.ModelAdmin):
    """Admin configuration for WalletCurrency."""

    list_display = (
        "id",
        "wallet",
        "currency",
        "opening_balance",
        "is_active",
        "created_at",
    )
    list_filter = ("currency", "is_active", "created_at")
    search_fields = ("wallet__name", "wallet__user__email", "currency")
    readonly_fields = ("id", "wallet", "created_at", "updated_at")
    list_select_related = ("wallet", "wallet__user")
