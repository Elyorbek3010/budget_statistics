"""Business logic and execution engine for recurring transactions."""

from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from typing import Any
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.categories.models import Category
from apps.transactions.services import create_transaction
from apps.wallets.models import WalletCurrency

from .models import RecurringExecution, RecurringRule
from .recurrence import (
    calculate_next_run,
    calculate_next_run_after,
    compute_first_run_at,
    validate_timezone_name,
)

MAX_CATCHUP_OCCURRENCES_PER_RUN = 12


def _validate_rule_fields(
    *,
    user: Any,
    wallet_currency: WalletCurrency,
    category: Category,
    transaction_type: str,
    income_classification: str | None,
    amount: Decimal,
    frequency: str,
    interval: int,
    weekday: int | None,
    day_of_month: int | None,
    start_date: Any,
    end_date: Any,
    timezone_name: str,
) -> None:
    """Validate ownership, financial rules, and schedule parameters."""
    if amount is None or amount <= Decimal("0"):
        raise ValidationError({"amount": "Amount must be greater than zero."})

    if interval is None or interval < 1:
        raise ValidationError({"interval": "Interval must be at least 1."})

    if wallet_currency.wallet.user_id != user.id:
        raise ValidationError(
            {"wallet_currency": "Wallet currency does not belong to your wallet."}
        )
    if not wallet_currency.is_active:
        raise ValidationError(
            {"wallet_currency": "Selected wallet currency is inactive."}
        )

    if category.user_id is not None and category.user_id != user.id:
        raise ValidationError(
            {"category": "You do not have permission to use this category."}
        )
    if not category.is_active:
        raise ValidationError({"category": "Selected category is inactive."})
    if category.category_type != transaction_type:
        raise ValidationError(
            {"category": "Category type must match the transaction type."}
        )

    if transaction_type == RecurringRule.TransactionType.INCOME:
        valid_classifications = {
            RecurringRule.IncomeClassification.FIXED,
            RecurringRule.IncomeClassification.VARIABLE,
            RecurringRule.IncomeClassification.OTHER,
        }
        if income_classification not in valid_classifications:
            raise ValidationError(
                {
                    "income_classification": (
                        "Income recurring rules require FIXED, VARIABLE, or OTHER."
                    )
                }
            )
    elif transaction_type == RecurringRule.TransactionType.EXPENSE:
        if income_classification is not None:
            raise ValidationError(
                {
                    "income_classification": (
                        "Expense recurring rules cannot have an income classification."
                    )
                }
            )
    else:
        raise ValidationError({"transaction_type": "Invalid transaction type."})

    validate_timezone_name(timezone_name)

    if end_date is not None and end_date < start_date:
        raise ValidationError(
            {"end_date": "End date cannot be earlier than start date."}
        )

    if frequency == RecurringRule.Frequency.WEEKLY and weekday is not None:
        if not (0 <= weekday <= 6):
            raise ValidationError({"weekday": "Weekday must be between 0 and 6."})

    if frequency == RecurringRule.Frequency.MONTHLY and day_of_month is not None:
        if not (1 <= day_of_month <= 31):
            raise ValidationError(
                {"day_of_month": "Day of month must be between 1 and 31."}
            )


@transaction.atomic
def create_recurring_rule(
    *,
    user: Any,
    wallet_currency: WalletCurrency,
    category: Category,
    transaction_type: str,
    income_classification: str | None,
    amount: Decimal,
    description: str,
    frequency: str,
    interval: int,
    weekday: int | None,
    day_of_month: int | None,
    start_date: Any,
    start_time: Any,
    timezone_name: str,
    end_date: Any = None,
) -> RecurringRule:
    """Create a validated recurring transaction rule."""
    normalized_weekday = weekday if frequency == RecurringRule.Frequency.WEEKLY else None
    normalized_dom = day_of_month if frequency == RecurringRule.Frequency.MONTHLY else None

    _validate_rule_fields(
        user=user,
        wallet_currency=wallet_currency,
        category=category,
        transaction_type=transaction_type,
        income_classification=income_classification,
        amount=amount,
        frequency=frequency,
        interval=interval,
        weekday=normalized_weekday,
        day_of_month=normalized_dom,
        start_date=start_date,
        end_date=end_date,
        timezone_name=timezone_name,
    )

    next_run_at = compute_first_run_at(
        frequency=frequency,
        interval=interval,
        start_date=start_date,
        start_time=start_time,
        timezone_name=timezone_name,
        weekday=normalized_weekday,
        day_of_month=normalized_dom,
    )

    tz = validate_timezone_name(timezone_name)
    if end_date is not None and next_run_at.astimezone(tz).date() > end_date:
        raise ValidationError(
            {"end_date": "No scheduled occurrences fall on or before end_date."}
        )

    return RecurringRule.objects.create(
        user=user,
        wallet_currency=wallet_currency,
        category=category,
        transaction_type=transaction_type,
        income_classification=income_classification,
        amount=amount,
        description=description or "",
        frequency=frequency,
        interval=interval,
        weekday=normalized_weekday,
        day_of_month=normalized_dom,
        start_date=start_date,
        start_time=start_time,
        timezone_name=timezone_name,
        end_date=end_date,
        next_run_at=next_run_at,
        status=RecurringRule.Status.ACTIVE,
    )


@transaction.atomic
def update_recurring_rule(
    *,
    rule: RecurringRule,
    data: dict[str, Any],
) -> RecurringRule:
    """Update an active or paused recurring rule safely."""
    locked_rule = RecurringRule.objects.select_for_update().get(pk=rule.pk)
    if locked_rule.status in {
        RecurringRule.Status.CANCELLED,
        RecurringRule.Status.COMPLETED,
    }:
        raise ValidationError(
            {"status": "Completed or cancelled recurring rules cannot be modified."}
        )

    schedule_fields = {
        "frequency",
        "interval",
        "weekday",
        "day_of_month",
        "start_date",
        "start_time",
        "timezone_name",
    }
    schedule_changed = any(field in data for field in schedule_fields)

    for field in (
        "wallet_currency",
        "category",
        "income_classification",
        "amount",
        "description",
        "frequency",
        "interval",
        "weekday",
        "day_of_month",
        "start_date",
        "start_time",
        "timezone_name",
        "end_date",
    ):
        if field in data:
            setattr(locked_rule, field, data[field])

    if locked_rule.frequency != RecurringRule.Frequency.WEEKLY:
        locked_rule.weekday = None
    if locked_rule.frequency != RecurringRule.Frequency.MONTHLY:
        locked_rule.day_of_month = None

    _validate_rule_fields(
        user=locked_rule.user,
        wallet_currency=locked_rule.wallet_currency,
        category=locked_rule.category,
        transaction_type=locked_rule.transaction_type,
        income_classification=locked_rule.income_classification,
        amount=locked_rule.amount,
        frequency=locked_rule.frequency,
        interval=locked_rule.interval,
        weekday=locked_rule.weekday,
        day_of_month=locked_rule.day_of_month,
        start_date=locked_rule.start_date,
        end_date=locked_rule.end_date,
        timezone_name=locked_rule.timezone_name,
    )

    if schedule_changed:
        first_run = compute_first_run_at(
            frequency=locked_rule.frequency,
            interval=locked_rule.interval,
            start_date=locked_rule.start_date,
            start_time=locked_rule.start_time,
            timezone_name=locked_rule.timezone_name,
            weekday=locked_rule.weekday,
            day_of_month=locked_rule.day_of_month,
        )
        if locked_rule.last_run_at is not None and first_run <= locked_rule.last_run_at:
            locked_rule.next_run_at = calculate_next_run_after(
                frequency=locked_rule.frequency,
                interval=locked_rule.interval,
                anchor_scheduled_at=first_run,
                after_dt=locked_rule.last_run_at,
                start_time=locked_rule.start_time,
                timezone_name=locked_rule.timezone_name,
                weekday=locked_rule.weekday,
                day_of_month=locked_rule.day_of_month,
            )
        else:
            locked_rule.next_run_at = first_run

    tz = validate_timezone_name(locked_rule.timezone_name)
    if (
        locked_rule.end_date is not None
        and locked_rule.next_run_at.astimezone(tz).date() > locked_rule.end_date
    ):
        locked_rule.status = RecurringRule.Status.COMPLETED

    locked_rule.last_error_code = ""
    locked_rule.save()
    return locked_rule


@transaction.atomic
def pause_recurring_rule(rule: RecurringRule) -> RecurringRule:
    """Pause an active recurring rule."""
    locked_rule = RecurringRule.objects.select_for_update().get(pk=rule.pk)
    if locked_rule.status in {
        RecurringRule.Status.CANCELLED,
        RecurringRule.Status.COMPLETED,
    }:
        raise ValidationError(
            {"status": "Completed or cancelled recurring rules cannot be paused."}
        )
    if locked_rule.status == RecurringRule.Status.PAUSED:
        return locked_rule
    locked_rule.status = RecurringRule.Status.PAUSED
    locked_rule.save(update_fields=["status", "updated_at"])
    return locked_rule


@transaction.atomic
def resume_recurring_rule(
    rule: RecurringRule, now: datetime | None = None
) -> RecurringRule:
    """Resume a paused recurring rule from the next future occurrence without catch-up."""
    current_time = now or timezone.now()
    locked_rule = RecurringRule.objects.select_for_update().get(pk=rule.pk)
    if locked_rule.status in {
        RecurringRule.Status.CANCELLED,
        RecurringRule.Status.COMPLETED,
    }:
        raise ValidationError(
            {"status": "Completed or cancelled recurring rules cannot be resumed."}
        )
    if locked_rule.status == RecurringRule.Status.ACTIVE:
        return locked_rule

    anchor = compute_first_run_at(
        frequency=locked_rule.frequency,
        interval=locked_rule.interval,
        start_date=locked_rule.start_date,
        start_time=locked_rule.start_time,
        timezone_name=locked_rule.timezone_name,
        weekday=locked_rule.weekday,
        day_of_month=locked_rule.day_of_month,
    )
    next_run = calculate_next_run_after(
        frequency=locked_rule.frequency,
        interval=locked_rule.interval,
        anchor_scheduled_at=anchor,
        after_dt=current_time,
        start_time=locked_rule.start_time,
        timezone_name=locked_rule.timezone_name,
        weekday=locked_rule.weekday,
        day_of_month=locked_rule.day_of_month,
    )

    tz = validate_timezone_name(locked_rule.timezone_name)
    if (
        locked_rule.end_date is not None
        and next_run.astimezone(tz).date() > locked_rule.end_date
    ):
        locked_rule.status = RecurringRule.Status.COMPLETED
    else:
        locked_rule.status = RecurringRule.Status.ACTIVE
        locked_rule.next_run_at = next_run

    locked_rule.last_error_code = ""
    locked_rule.save(
        update_fields=["status", "next_run_at", "last_error_code", "updated_at"]
    )
    return locked_rule


@transaction.atomic
def cancel_recurring_rule(rule: RecurringRule) -> RecurringRule:
    """Cancel a recurring rule permanently."""
    locked_rule = RecurringRule.objects.select_for_update().get(pk=rule.pk)
    if locked_rule.status == RecurringRule.Status.CANCELLED:
        return locked_rule
    locked_rule.status = RecurringRule.Status.CANCELLED
    locked_rule.save(update_fields=["status", "updated_at"])
    return locked_rule


def _classify_execution_error(exc: Exception) -> str:
    """Map an execution exception to a safe, non-sensitive error code."""
    if isinstance(exc, ValidationError):
        detail = exc.detail
        if isinstance(detail, dict):
            if "category" in detail:
                return "INVALID_OR_INACTIVE_CATEGORY"
            if "wallet_currency" in detail:
                return "INVALID_OR_INACTIVE_WALLET_CURRENCY"
        return "VALIDATION_ERROR"
    return "EXECUTION_FAILED"


@transaction.atomic
def execute_recurring_occurrence(
    rule_id: Any, now: datetime | None = None
) -> RecurringExecution | None:
    """Execute one due occurrence of a recurring rule idempotently."""
    current_time = (now or timezone.now()).astimezone(dt_timezone.utc)
    locked_rule = (
        RecurringRule.objects.select_for_update()
        .select_related("user", "wallet_currency", "category")
        .get(pk=rule_id)
    )

    if locked_rule.status != RecurringRule.Status.ACTIVE:
        return None
    if locked_rule.next_run_at > current_time:
        return None

    scheduled_for = locked_rule.next_run_at
    tz = validate_timezone_name(locked_rule.timezone_name)

    if (
        locked_rule.end_date is not None
        and scheduled_for.astimezone(tz).date() > locked_rule.end_date
    ):
        locked_rule.status = RecurringRule.Status.COMPLETED
        locked_rule.save(update_fields=["status", "updated_at"])
        return None

    existing = RecurringExecution.objects.filter(
        recurring_rule=locked_rule,
        scheduled_for=scheduled_for,
    ).first()

    next_run = calculate_next_run(
        frequency=locked_rule.frequency,
        interval=locked_rule.interval,
        current_scheduled_at=scheduled_for,
        start_time=locked_rule.start_time,
        timezone_name=locked_rule.timezone_name,
        weekday=locked_rule.weekday,
        day_of_month=locked_rule.day_of_month,
    )

    if (
        existing is not None
        and existing.status == RecurringExecution.ExecutionStatus.SUCCESS
    ):
        if (
            locked_rule.end_date is not None
            and next_run.astimezone(tz).date() > locked_rule.end_date
        ):
            locked_rule.status = RecurringRule.Status.COMPLETED
        else:
            locked_rule.next_run_at = next_run
        locked_rule.save(update_fields=["status", "next_run_at", "updated_at"])
        return existing

    execution: RecurringExecution | None = None
    should_advance = True
    try:
        with transaction.atomic():
            if not locked_rule.wallet_currency.is_active:
                raise ValidationError(
                    {"wallet_currency": "Wallet currency is inactive."}
                )

            tx = create_transaction(
                user=locked_rule.user,
                wallet_currency_id=locked_rule.wallet_currency_id,
                category=locked_rule.category,
                transaction_type=locked_rule.transaction_type,
                amount=locked_rule.amount,
                transaction_date=scheduled_for,
                income_classification=locked_rule.income_classification,
                description=locked_rule.description,
            )

            if existing is not None:
                existing.transaction = tx
                existing.status = RecurringExecution.ExecutionStatus.SUCCESS
                existing.error_code = ""
                existing.executed_at = current_time
                existing.save(
                    update_fields=[
                        "transaction",
                        "status",
                        "error_code",
                        "executed_at",
                    ]
                )
                execution = existing
            else:
                execution = RecurringExecution.objects.create(
                    recurring_rule=locked_rule,
                    scheduled_for=scheduled_for,
                    transaction=tx,
                    status=RecurringExecution.ExecutionStatus.SUCCESS,
                    error_code="",
                    executed_at=current_time,
                )
    except IntegrityError:
        existing_after_race = RecurringExecution.objects.filter(
            recurring_rule=locked_rule,
            scheduled_for=scheduled_for,
        ).first()
        if existing_after_race is not None:
            return existing_after_race
        execution = RecurringExecution.objects.create(
            recurring_rule=locked_rule,
            scheduled_for=scheduled_for,
            transaction=None,
            status=RecurringExecution.ExecutionStatus.FAILED,
            error_code="DUPLICATE_OR_INTEGRITY_ERROR",
            executed_at=current_time,
        )
        locked_rule.last_error_code = "DUPLICATE_OR_INTEGRITY_ERROR"
        should_advance = False
    except Exception as exc:
        error_code = _classify_execution_error(exc)
        if existing is not None:
            existing.transaction = None
            existing.status = RecurringExecution.ExecutionStatus.FAILED
            existing.error_code = error_code
            existing.executed_at = current_time
            existing.save(
                update_fields=[
                    "transaction",
                    "status",
                    "error_code",
                    "executed_at",
                ]
            )
            execution = existing
        else:
            execution = RecurringExecution.objects.create(
                recurring_rule=locked_rule,
                scheduled_for=scheduled_for,
                transaction=None,
                status=RecurringExecution.ExecutionStatus.FAILED,
                error_code=error_code,
                executed_at=current_time,
            )
        locked_rule.last_error_code = error_code
        # Keep next_run_at unchanged on transient/unexpected failures so retry works safely.
        if error_code == "EXECUTION_FAILED":
            should_advance = False
    else:
        locked_rule.last_run_at = scheduled_for
        locked_rule.last_error_code = ""

    if should_advance:
        if (
            locked_rule.end_date is not None
            and next_run.astimezone(tz).date() > locked_rule.end_date
        ):
            locked_rule.status = RecurringRule.Status.COMPLETED
        else:
            locked_rule.next_run_at = next_run

    locked_rule.save(
        update_fields=[
            "status",
            "next_run_at",
            "last_run_at",
            "last_error_code",
            "updated_at",
        ]
    )
    if execution is not None:
        from apps.notifications.services import create_recurring_notification

        is_success = (
            execution.status == RecurringExecution.ExecutionStatus.SUCCESS
        )
        # Do not spam users on transient retryable errors (EXECUTION_FAILED).
        notify_failure = execution.error_code != "EXECUTION_FAILED"
        create_recurring_notification(
            rule=locked_rule,
            execution=execution,
            is_success=is_success,
            notify_failure=notify_failure,
        )
    return execution


def process_due_recurring_rules(
    *,
    now: datetime | None = None,
    max_per_rule: int = MAX_CATCHUP_OCCURRENCES_PER_RUN,
) -> dict[str, int]:
    """Process all due active recurring rules with bounded catch-up per rule."""
    current_time = (now or timezone.now()).astimezone(dt_timezone.utc)
    due_rule_ids = list(
        RecurringRule.objects.filter(
            status=RecurringRule.Status.ACTIVE,
            next_run_at__lte=current_time,
        ).values_list("id", flat=True)
    )

    processed = 0
    succeeded = 0
    failed = 0

    for rule_id in due_rule_ids:
        for _ in range(max_per_rule):
            execution = execute_recurring_occurrence(rule_id, now=current_time)
            if execution is None:
                break
            processed += 1
            if execution.status == RecurringExecution.ExecutionStatus.SUCCESS:
                succeeded += 1
            else:
                failed += 1
                break

    return {
        "processed": processed,
        "succeeded": succeeded,
        "failed": failed,
    }


@transaction.atomic
def confirm_template_transaction(
    *,
    rule: RecurringRule,
    user: Any,
    amount: Decimal | None = None,
    description: str | None = None,
    transaction_date: datetime | None = None,
):
    """Manually confirm a saved template and record an actual Transaction."""
    locked_rule = (
        RecurringRule.objects.select_for_update()
        .select_related("wallet_currency", "category")
        .get(pk=rule.pk, user=user)
    )
    if locked_rule.status == RecurringRule.Status.CANCELLED:
        raise ValidationError(
            {"status": "Cancelled templates cannot be used to create transactions."}
        )

    final_amount = amount if amount is not None else locked_rule.amount
    final_description = (
        description if description is not None else locked_rule.description
    )
    final_date = transaction_date if transaction_date is not None else timezone.now()

    tx = create_transaction(
        user=user,
        wallet_currency_id=locked_rule.wallet_currency_id,
        category=locked_rule.category,
        transaction_type=locked_rule.transaction_type,
        amount=final_amount,
        transaction_date=final_date,
        income_classification=locked_rule.income_classification,
        description=final_description,
    )
    locked_rule.last_run_at = final_date
    locked_rule.last_error_code = ""
    locked_rule.save(update_fields=["last_run_at", "last_error_code", "updated_at"])
    return tx


def get_monthly_financial_summary(
    *,
    user: Any,
    month: str,
    currency: str,
) -> dict[str, Any]:
    """Compute monthly salary, planned vs actual expenses, savings allocation, and top categories."""
    from datetime import date as dt_date, time as dt_time
    from decimal import ROUND_HALF_UP
    from django.db.models import DecimalField, Q, Sum, Value
    from django.db.models.functions import Coalesce
    from apps.budgets.models import Budget
    from apps.budgets.services import parse_month_to_period_start
    from apps.savings.models import SavingsGoalEntry
    from apps.transactions.models import Transaction
    from apps.transactions.services import calculate_currency_balance

    zero_dec = Decimal("0.0000")
    dec_out = DecimalField(max_digits=20, decimal_places=4)
    zero_val = Value(zero_dec, output_field=dec_out)

    period_start = parse_month_to_period_start(month)
    if period_start.month == 12:
        next_month = dt_date(period_start.year + 1, 1, 1)
    else:
        next_month = dt_date(period_start.year, period_start.month + 1, 1)

    start_dt = datetime.combine(period_start, dt_time.min, tzinfo=dt_timezone.utc)
    end_dt = datetime.combine(next_month, dt_time.min, tzinfo=dt_timezone.utc)

    currency_code = currency.strip().upper()
    wallet_currency = (
        WalletCurrency.objects.select_related("wallet")
        .filter(wallet__user=user, currency=currency_code)
        .first()
    )

    if wallet_currency is None:
        return {
            "month": period_start.strftime("%Y-%m"),
            "currency": currency_code,
            "monthly_salary": zero_dec,
            "planned_expenses": zero_dec,
            "actual_expenses": zero_dec,
            "remaining_planned_allocation": zero_dec,
            "savings_allocation": zero_dec,
            "actual_wallet_balance": zero_dec,
            "top_spending_categories": [],
        }

    tx_agg = Transaction.objects.filter(
        user=user,
        wallet_currency=wallet_currency,
        is_voided=False,
        transaction_date__gte=start_dt,
        transaction_date__lt=end_dt,
    ).aggregate(
        income=Coalesce(
            Sum("amount", filter=Q(transaction_type=Transaction.TransactionType.INCOME)),
            zero_val,
        ),
        expenses=Coalesce(
            Sum("amount", filter=Q(transaction_type=Transaction.TransactionType.EXPENSE)),
            zero_val,
        ),
    )

    planned_expenses = Budget.objects.filter(
        user=user,
        wallet_currency=wallet_currency,
        period_start=period_start,
        is_active=True,
    ).aggregate(total=Coalesce(Sum("amount"), zero_val))["total"]

    savings_agg = SavingsGoalEntry.objects.filter(
        savings_goal__user=user,
        savings_goal__wallet_currency=wallet_currency,
        is_voided=False,
        entry_date__gte=period_start,
        entry_date__lt=next_month,
    ).aggregate(
        contributions=Coalesce(
            Sum("amount", filter=Q(entry_type=SavingsGoalEntry.EntryType.CONTRIBUTION)),
            zero_val,
        ),
        withdrawals=Coalesce(
            Sum("amount", filter=Q(entry_type=SavingsGoalEntry.EntryType.WITHDRAWAL)),
            zero_val,
        ),
    )

    actual_expenses = tx_agg["expenses"]
    monthly_salary = tx_agg["income"]
    savings_allocation = savings_agg["contributions"] - savings_agg["withdrawals"]
    actual_wallet_balance = calculate_currency_balance(wallet_currency)

    category_rows = (
        Transaction.objects.filter(
            user=user,
            wallet_currency=wallet_currency,
            is_voided=False,
            transaction_type=Transaction.TransactionType.EXPENSE,
            transaction_date__gte=start_dt,
            transaction_date__lt=end_dt,
        )
        .values(
            "category_id",
            "category__name",
            "category__system_key",
            "category__icon",
            "category__color",
        )
        .annotate(total_amount=Coalesce(Sum("amount"), zero_val))
        .order_by("-total_amount")
    )

    top_categories = []
    for row in category_rows:
        pct = (
            ((row["total_amount"] / actual_expenses) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if actual_expenses > zero_dec
            else Decimal("0.00")
        )
        top_categories.append(
            {
                "category_id": row["category_id"],
                "category_name": row["category__name"],
                "category_system_key": row["category__system_key"],
                "category_icon": row["category__icon"],
                "category_color": row["category__color"],
                "total_amount": row["total_amount"],
                "percentage": pct,
            }
        )

    return {
        "month": period_start.strftime("%Y-%m"),
        "currency": currency_code,
        "monthly_salary": monthly_salary,
        "planned_expenses": planned_expenses,
        "actual_expenses": actual_expenses,
        "remaining_planned_allocation": planned_expenses - actual_expenses,
        "savings_allocation": savings_allocation,
        "actual_wallet_balance": actual_wallet_balance,
        "top_spending_categories": top_categories,
    }
