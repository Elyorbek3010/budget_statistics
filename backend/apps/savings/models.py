"""Savings goal and entry models (allocation-only, separate from wallet ledger)."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class SavingsGoal(models.Model):
    """User-owned savings target in a single wallet currency."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="savings_goals",
    )
    wallet_currency = models.ForeignKey(
        "wallets.WalletCurrency",
        on_delete=models.PROTECT,
        related_name="savings_goals",
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    target_amount = models.DecimalField(
        max_digits=20,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    target_date = models.DateField(null=True, blank=True)
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "savings goal"
        verbose_name_plural = "savings goals"
        ordering = ["is_archived", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(target_amount__gt=Decimal("0.0000")),
                name="savings_goal_target_positive",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "is_archived"],
                name="savings_goal_user_arch_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.wallet_currency.currency})"


class SavingsGoalEntry(models.Model):
    """Contribution or withdrawal allocation against a SavingsGoal."""

    class EntryType(models.TextChoices):
        CONTRIBUTION = "CONTRIBUTION", "Contribution"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    savings_goal = models.ForeignKey(
        SavingsGoal,
        on_delete=models.CASCADE,
        related_name="entries",
    )
    entry_type = models.CharField(max_length=15, choices=EntryType.choices)
    amount = models.DecimalField(
        max_digits=20,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    entry_date = models.DateField()
    description = models.CharField(max_length=500, blank=True, default="")
    is_voided = models.BooleanField(default=False)
    voided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "savings goal entry"
        verbose_name_plural = "savings goal entries"
        ordering = ["-entry_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0.0000")),
                name="savings_entry_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_voided=False, voided_at__isnull=True)
                    | models.Q(is_voided=True, voided_at__isnull=False)
                ),
                name="savings_entry_voided_at_consistency",
            ),
        ]
        indexes = [
            models.Index(
                fields=["savings_goal", "-entry_date"],
                name="savings_entry_goal_date_idx",
            ),
            models.Index(
                fields=["savings_goal", "is_voided", "entry_type"],
                name="savings_entry_void_type_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entry_type} {self.amount} -> {self.savings_goal.name}"
