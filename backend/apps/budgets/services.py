"""Domain services for monthly budget creation and spending aggregation."""

from datetime import date, datetime, time
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from zoneinfo import ZoneInfo
from django.db import IntegrityError, transaction
from django.db.models import DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth
from rest_framework.exceptions import ValidationError
from apps.analytics.services import resolve_timezone
from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.users.models import User
from apps.wallets.models import WalletCurrency
from .models import Budget

ZERO_DECIMAL = Decimal("0.0000")
DECIMAL_OUT = DecimalField(max_digits=20, decimal_places=4)


def parse_month_to_period_start(month_str: str) -> date:
    """Parse 'YYYY-MM' into the first calendar day of that month."""
    cleaned = month_str.strip()
    parts = cleaned.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise ValidationError({"month": "Month must be in YYYY-MM format."})
    try:
        year = int(parts[0])
        month = int(parts[1])
        return date(year, month, 1)
    except ValueError as exc:
        raise ValidationError({"month": "Invalid YYYY-MM month value."}) from exc


def _month_datetime_bounds(period_start: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    start_dt = datetime.combine(period_start, time.min, tzinfo=tz)
    if period_start.month == 12:
        next_month = date(period_start.year + 1, 1, 1)
    else:
        next_month = date(period_start.year, period_start.month + 1, 1)
    end_dt = datetime.combine(next_month, time.min, tzinfo=tz)
    return start_dt, end_dt


def _derive_budget_status(percentage_used: Decimal) -> str:
    if percentage_used > Decimal("100.00"):
        return "EXCEEDED"
    if percentage_used >= Decimal("80.00"):
        return "WARNING"
    return "NORMAL"


def create_budget(
    *,
    user: User,
    wallet_currency_id: Any,
    category: Category,
    amount: Decimal,
    month: str,
) -> Budget:
    """Create a monthly category-specific budget for the authenticated user."""
    period_start = parse_month_to_period_start(month)

    wallet_currency = (
        WalletCurrency.objects.select_related("wallet")
        .filter(id=wallet_currency_id, wallet__user=user)
        .first()
    )
    if wallet_currency is None:
        raise ValidationError(
            {"wallet_currency": "Wallet currency not found in your wallet."}
        )

    if category.user_id is not None and category.user_id != user.id:
        raise ValidationError(
            {"category": "Category is not accessible for your account."}
        )
    if not category.is_active:
        raise ValidationError(
            {"category": "Inactive categories cannot be used for new budgets."}
        )
    if category.category_type != Category.CategoryType.EXPENSE:
        raise ValidationError(
            {"category": "Budgets can only be created for EXPENSE categories."}
        )
    if amount <= ZERO_DECIMAL:
        raise ValidationError({"amount": "Budget amount must be greater than zero."})

    try:
        with transaction.atomic():
            return Budget.objects.create(
                user=user,
                wallet_currency=wallet_currency,
                category=category,
                amount=amount,
                period_start=period_start,
            )
    except IntegrityError as exc:
        raise ValidationError(
            {
                "non_field_errors": (
                    "A budget for this currency, category, and month already exists."
                )
            }
        ) from exc


def update_budget(
    *,
    budget: Budget,
    amount: Decimal | None = None,
    is_active: bool | None = None,
) -> Budget:
    """Update amount or active status of an existing budget."""
    update_fields: list[str] = ["updated_at"]
    if amount is not None:
        if amount <= ZERO_DECIMAL:
            raise ValidationError(
                {"amount": "Budget amount must be greater than zero."}
            )
        budget.amount = amount
        update_fields.append("amount")
    if is_active is not None:
        budget.is_active = is_active
        update_fields.append("is_active")

    with transaction.atomic():
        budget.save(update_fields=update_fields)
    return budget


def deactivate_budget(budget: Budget) -> Budget:
    """Soft-deactivate a budget while preserving planning history."""
    if budget.is_active:
        budget.is_active = False
        budget.save(update_fields=["is_active", "updated_at"])
    return budget


def attach_budget_progress(
    budgets: list[Budget],
    *,
    user: User,
    tz_name: str | None = None,
) -> list[dict[str, Any]]:
    """Compute spent_amount, remaining_amount, percentage_used, and status without N+1 queries."""
    if not budgets:
        return []

    tz = resolve_timezone(tz_name)
    min_period = min(b.period_start for b in budgets)
    max_period = max(b.period_start for b in budgets)
    range_start, _ = _month_datetime_bounds(min_period, tz)
    _, range_end = _month_datetime_bounds(max_period, tz)

    wc_ids = {b.wallet_currency_id for b in budgets}
    cat_ids = {b.category_id for b in budgets}

    zero = Value(ZERO_DECIMAL, output_field=DECIMAL_OUT)
    rows = (
        Transaction.objects.filter(
            user=user,
            is_voided=False,
            transaction_type=Transaction.TransactionType.EXPENSE,
            wallet_currency_id__in=wc_ids,
            category_id__in=cat_ids,
            transaction_date__gte=range_start,
            transaction_date__lt=range_end,
        )
        .annotate(month_bucket=TruncMonth("transaction_date", tzinfo=tz))
        .values("wallet_currency_id", "category_id", "month_bucket")
        .annotate(spent=Coalesce(Sum("amount"), zero))
    )

    spent_map: dict[tuple[Any, Any, date], Decimal] = {}
    for row in rows:
        bucket_dt = row["month_bucket"]
        if bucket_dt is None:
            continue
        local_month = bucket_dt.astimezone(tz).date().replace(day=1)
        spent_map[(row["wallet_currency_id"], row["category_id"], local_month)] = (
            row["spent"]
        )

    results: list[dict[str, Any]] = []
    for budget in budgets:
        spent_amount = spent_map.get(
            (budget.wallet_currency_id, budget.category_id, budget.period_start),
            ZERO_DECIMAL,
        )
        remaining_amount = budget.amount - spent_amount
        percentage_used = (
            (spent_amount / budget.amount) * Decimal("100")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        results.append(
            {
                "id": budget.id,
                "wallet_currency": budget.wallet_currency_id,
                "currency": budget.wallet_currency.currency,
                "category": budget.category_id,
                "category_name": budget.category.name,
                "category_system_key": budget.category.system_key,
                "category_icon": budget.category.icon,
                "category_color": budget.category.color,
                "month": budget.period_start.strftime("%Y-%m"),
                "period_start": budget.period_start,
                "budget_amount": budget.amount,
                "spent_amount": spent_amount,
                "remaining_amount": remaining_amount,
                "percentage_used": percentage_used,
                "status": _derive_budget_status(percentage_used),
                "is_active": budget.is_active,
                "created_at": budget.created_at,
                "updated_at": budget.updated_at,
            }
        )

    return results
