"""URL routes for wallet and wallet currency endpoints."""

from django.urls import path
from .views import (
    MainWalletView,
    WalletCurrencyCreateView,
    WalletCurrencyDetailView,
)

app_name = "wallets"

urlpatterns = [
    path("wallet/", MainWalletView.as_view(), name="wallet-detail"),
    path(
        "wallet/currencies/",
        WalletCurrencyCreateView.as_view(),
        name="wallet-currency-create",
    ),
    path(
        "wallet/currencies/<uuid:currency_id>/",
        WalletCurrencyDetailView.as_view(),
        name="wallet-currency-detail",
    ),
]
