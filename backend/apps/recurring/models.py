"""Recurring transaction rule and execution models for SALARYFLOW."""

import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class RecurringRule(models.Model):
    """Scheduled recurring income or expense rule."""

    class TransactionType(models.TextChoices):
        INCOME = "INCOME", "Income"
        EXPENSE = "EXPENSE", "Expense"

    class IncomeClassification(models.TextChoices):
        FIXED = "FIXED", "Fixed"
        VARIABLE = "VARIABLE", "Variable"
        OTHER = "OTHER", "Other"

    class Frequency(models.TextChoices):
        DAILY = "DAILY", "Daily"
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recurring_rules",
    )
    wallet_currency = models.ForeignKey(
        "wallets.WalletCurrency",
        on_delete=models.PROTECT,
        related_name="recurring_rules",
    )
    category = models.ForeignKey(
        "categories.Category",
        on_delete=models.PROTECT,
        related_name="recurring_rules",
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
    frequency = models.CharField(
        max_length=10,
        choices=Frequency.choices,
    )
    interval = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    weekday = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(6)],
    )
    day_of_month = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(31)],
    )
    start_date = models.DateField()
    start_time = models.TimeField()
    timezone_name = models.CharField(max_length=64, default="UTC")
    end_date = models.DateField(null=True, blank=True)
    next_run_at = models.DateTimeField()
    last_run_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    last_error_code = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "recurring rule"
        verbose_name_plural = "recurring rules"
        ordering = ["next_run_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=Decimal("0.0000")),
                name="recurring_rule_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(interval__gte=1),
                name="recurring_rule_interval_positive",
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
                name="recurring_rule_income_classification_matches_type",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(weekday__isnull=True)
                    | models.Q(weekday__gte=0, weekday__lte=6)
                ),
                name="recurring_rule_weekday_range",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(day_of_month__isnull=True)
                    | models.Q(day_of_month__gte=1, day_of_month__lte=31)
                ),
                name="recurring_rule_day_of_month_range",
            ),
        ]
        indexes = [
            models.Index(
                fields=["status", "next_run_at"],
                name="rec_rule_status_next_idx",
            ),
            models.Index(
                fields=["user", "status"],
                name="rec_rule_user_status_idx",
            ),
            models.Index(
                fields=["user", "-created_at"],
                name="rec_rule_user_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.transaction_type} {self.amount} ({self.frequency}/{self.status})"


class RecurringExecution(models.Model):
    """Idempotent execution log for each scheduled recurring occurrence."""

    class ExecutionStatus(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recurring_rule = models.ForeignKey(
        RecurringRule,
        on_delete=models.CASCADE,
        related_name="executions",
    )
    scheduled_for = models.DateTimeField()
    transaction = models.OneToOneField(
        "transactions.Transaction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recurring_execution",
    )
    status = models.CharField(
        max_length=10,
        choices=ExecutionStatus.choices,
    )
    error_code = models.CharField(max_length=64, blank=True, default="")
    executed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "recurring execution"
        verbose_name_plural = "recurring executions"
        ordering = ["-scheduled_for", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["recurring_rule", "scheduled_for"],
                name="unique_recurring_execution_per_schedule",
            ),
        ]
        indexes = [
            models.Index(
                fields=["recurring_rule", "-scheduled_for"],
                name="rec_exec_rule_sched_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.recurring_rule_id} @ {self.scheduled_for.isoformat()} ({self.status})"
