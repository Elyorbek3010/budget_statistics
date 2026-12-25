"""Wallet and multi-currency models for SALARYFLOW."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Wallet(models.Model):
    """Single main wallet container owned by a user."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wallet",
    )
    name = models.CharField(max_length=100, default="Main Wallet")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "wallet"
        verbose_name_plural = "wallets"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.user.email})"


class WalletCurrency(models.Model):
    """Currency-specific balance entry inside a user's wallet."""

    class Currency(models.TextChoices):
        UZS = "UZS", "Uzbekistani Som"
        USD = "USD", "US Dollar"
        EUR = "EUR", "Euro"
        RUB = "RUB", "Russian Ruble"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.CASCADE,
        related_name="currencies",
    )
    currency = models.CharField(max_length=3, choices=Currency.choices)
    opening_balance = models.DecimalField(
        max_digits=20,
        decimal_places=4,
        default=Decimal("0.0000"),
        validators=[MinValueValidator(Decimal("0.0000"))],
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "wallet currency"
        verbose_name_plural = "wallet currencies"
        ordering = ["currency"]
        constraints = [
            models.UniqueConstraint(
                fields=["wallet", "currency"],
                name="unique_wallet_currency",
            ),
            models.CheckConstraint(
                condition=models.Q(opening_balance__gte=Decimal("0.0000")),
                name="wallet_currency_non_negative_opening_balance",
            ),
        ]
        indexes = [
            models.Index(
                fields=["wallet", "is_active"],
                name="wallet_currency_active_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.wallet_id} - {self.currency}"
