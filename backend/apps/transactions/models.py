"""Transaction ledger models for SALARYFLOW."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Transaction(models.Model):
    """Immutable-history income or expense ledger entry."""

    class TransactionType(models.TextChoices):
        INCOME = "INCOME", "Income"
        EXPENSE = "EXPENSE", "Expense"

    class IncomeClassification(models.TextChoices):
        FIXED = "FIXED", "Fixed"
        VARIABLE = "VARIABLE", "Variable"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    wallet_currency = models.ForeignKey(
        "wallets.WalletCurrency",
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    transaction_type = models.CharField(
        max_length=10,
        choices=TransactionType.choices,
    )
    income_classification = models.CharField(
        max_length=10,
        choices=IncomeClassification.choices,
        null=True,
        blank=True,
    )
    amount = models.DecimalField(
        max_digits=20,
        decimal_places=4,
        validators=[MinValueValidator(Decimal("0.0001"))],
    )
    description = models.CharField(max_length=500, blank=True, default="")
    transaction_date = models.DateTimeField()
    is_voided = models.BooleanField(default=False)
    voided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "transaction"
        verbose_name_plural = "transactions"
        ordering = ["-transaction_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0.0000")),
                name="transaction_amount_positive",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        transaction_type="EXPENSE",
                        income_classification__isnull=True,
                    )
                    | models.Q(
                        transaction_type="INCOME",
                        income_classification__isnull=False,
                    )
                ),
                name="transaction_income_classification_matches_type",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_voided=False, voided_at__isnull=True)
                    | models.Q(is_voided=True, voided_at__isnull=False)
                ),
                name="transaction_voided_at_consistency",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-transaction_date"],
                name="tx_user_date_idx",
            ),
            models.Index(
                fields=["user", "is_voided", "transaction_type"],
                name="tx_user_void_type_idx",
            ),
            models.Index(
                fields=["wallet_currency", "is_voided", "transaction_type"],
                name="tx_wc_void_type_idx",
            ),
            models.Index(
                fields=["category", "-transaction_date"],
                name="tx_category_date_idx",
            ),
        ]

    @property
    def currency(self) -> str:
        """Derive currency code from the associated WalletCurrency."""
        return self.wallet_currency.currency

    def __str__(self) -> str:
        return (
            f"{self.transaction_type} {self.amount} "
            f"{self.wallet_currency.currency} ({self.user.email})"
        )
