"""Monthly category-specific budget models."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Budget(models.Model):
    """Monthly spending limit for a single expense category and currency."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="budgets",
    )
    wallet_currency = models.ForeignKey(
        "wallets.WalletCurrency",
        on_delete=models.PROTECT,
        related_name="budgets",
    )
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="budgets",
    )
    amount = models.DecimalField(
        max_digits=20,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    period_start = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "budget"
        verbose_name_plural = "budgets"
        ordering = ["-period_start", "category__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "wallet_currency", "category", "period_start"],
                name="unique_user_currency_category_month_budget",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0.0000")),
                name="budget_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(period_start__day=1),
                name="budget_period_start_first_of_month",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "period_start", "is_active"],
                name="budget_user_period_active_idx",
            ),
            models.Index(
                fields=["user", "wallet_currency", "period_start"],
                name="budget_user_wc_period_idx",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.period_start and self.period_start.day != 1:
            raise ValidationError(
                {"period_start": "period_start must be the first day of a month."}
            )

    def __str__(self) -> str:
        return (
            f"{self.category.name} ({self.period_start:%Y-%m}) "
            f"{self.amount} {self.wallet_currency.currency}"
        )
