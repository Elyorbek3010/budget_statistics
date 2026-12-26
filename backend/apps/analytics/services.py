"""Financial analytics aggregation services using Decimal arithmetic."""

from datetime import datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce, TruncDay, TruncMonth, TruncWeek
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.exceptions import ValidationError
from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.users.models import User
from apps.wallets.models import WalletCurrency

ZERO_DECIMAL = Decimal("0.0000")
DECIMAL_OUT = DecimalField(max_digits=20, decimal_places=4)
VALID_PERIODS = {"daily", "weekly", "monthly", "yearly"}
VALID_INTERVALS = {"daily", "weekly", "monthly"}


def resolve_timezone(tz_name: str | None = None) -> ZoneInfo:
    """Resolve user/request timezone, falling back to Django active timezone."""
    if tz_name:
        try:
            return ZoneInfo(tz_name.strip())
        except ZoneInfoNotFoundError as exc:
            raise ValidationError({"tz": f"Invalid timezone: {tz_name}"}) from exc
    current = timezone.get_current_timezone()
    if isinstance(current, ZoneInfo):
        return current
    return ZoneInfo(str(current))


def validate_currency(user: User, currency: str | None) -> str:
    """Validate requested currency or fall back to user's preferred currency."""
    target = (currency or user.preferred_currency or "UZS").strip().upper()
    if target not in WalletCurrency.Currency.values:
        raise ValidationError({"currency": "Unsupported currency code."})
    return target


def _parse_bound(raw: str, is_end: bool, tz: ZoneInfo) -> datetime:
    dt = parse_datetime(raw)
    if dt is not None:
        if timezone.is_naive(dt):
            return dt.replace(tzinfo=tz)
        return dt.astimezone(tz)

    d = parse_date(raw)
    if d is not None:
        t = time.max if is_end else time.min
        return datetime.combine(d, t, tzinfo=tz)

    raise ValidationError({"date": f"Invalid date/datetime format: {raw}"})


def resolve_period_bounds(
    *,
    period: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    tz_name: str | None = None,
) -> tuple[datetime, datetime, ZoneInfo]:
    """Resolve timezone-aware [period_start, period_end] bounds."""
    tz = resolve_timezone(tz_name)
    now_local = timezone.now().astimezone(tz)
    selected_period = (period or "monthly").strip().lower()

    if selected_period not in VALID_PERIODS:
        raise ValidationError(
            {"period": "Period must be one of: daily, weekly, monthly, yearly."}
        )

    if selected_period == "daily":
        default_start = datetime.combine(now_local.date(), time.min, tzinfo=tz)
    elif selected_period == "weekly":
        default_start = datetime.combine(
            now_local.date() - timedelta(days=6), time.min, tzinfo=tz
        )
    elif selected_period == "yearly":
        default_start = datetime.combine(
            now_local.date().replace(month=1, day=1), time.min, tzinfo=tz
        )
    else:
        default_start = datetime.combine(
            now_local.date().replace(day=1), time.min, tzinfo=tz
        )

    default_end = datetime.combine(now_local.date(), time.max, tzinfo=tz)

    start_dt = _parse_bound(date_from, False, tz) if date_from else default_start
    end_dt = _parse_bound(date_to, True, tz) if date_to else default_end

    if start_dt > end_dt:
        raise ValidationError(
            {"date_from": "date_from cannot be later than date_to."}
        )

    return start_dt, end_dt, tz


def _aggregate_period_totals(
    *,
    user: User,
    currency: str,
    start_dt: datetime,
    end_dt: datetime,
) -> dict[str, Any]:
    zero = Value(ZERO_DECIMAL, output_field=DECIMAL_OUT)
    return Transaction.objects.filter(
        user=user,
        is_voided=False,
        wallet_currency__currency=currency,
        transaction_date__gte=start_dt,
        transaction_date__lte=end_dt,
    ).aggregate(
        total_income=Coalesce(
            Sum(
                "amount",
                filter=Q(transaction_type=Transaction.TransactionType.INCOME),
            ),
            zero,
        ),
        total_expenses=Coalesce(
            Sum(
                "amount",
                filter=Q(transaction_type=Transaction.TransactionType.EXPENSE),
            ),
            zero,
        ),
        transaction_count=Count("id"),
        income_transaction_count=Count(
            "id",
            filter=Q(transaction_type=Transaction.TransactionType.INCOME),
        ),
        expense_transaction_count=Count(
            "id",
            filter=Q(transaction_type=Transaction.TransactionType.EXPENSE),
        ),
    )


def get_overview_analytics(
    *,
    user: User,
    currency: str | None = None,
    period: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Compute income, expenses, net cash flow, and savings rate for a single currency."""
    target_currency = validate_currency(user, currency)
    start_dt, end_dt, _tz = resolve_period_bounds(
        period=period,
        date_from=date_from,
        date_to=date_to,
        tz_name=tz_name,
    )
    agg = _aggregate_period_totals(
        user=user,
        currency=target_currency,
        start_dt=start_dt,
        end_dt=end_dt,
    )

    total_income: Decimal = agg["total_income"]
    total_expenses: Decimal = agg["total_expenses"]
    net_cash_flow = total_income - total_expenses

    if total_income > Decimal("0"):
        savings_rate = (
            (net_cash_flow / total_income) * Decimal("100")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        savings_rate = Decimal("0.00")

    return {
        "currency": target_currency,
        "period_start": start_dt,
        "period_end": end_dt,
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_cash_flow": net_cash_flow,
        "transaction_count": agg["transaction_count"],
        "income_transaction_count": agg["income_transaction_count"],
        "expense_transaction_count": agg["expense_transaction_count"],
        "savings_rate": savings_rate,
    }


def _next_month_start(d: datetime) -> datetime:
    if d.month == 12:
        return d.replace(year=d.year + 1, month=1, day=1)
    return d.replace(month=d.month + 1, day=1)


def get_trends_analytics(
    *,
    user: User,
    currency: str | None = None,
    interval: str | None = None,
    period: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Compute chronological income/expense/net cash flow points with zero-filled gaps."""
    target_currency = validate_currency(user, currency)
    start_dt, end_dt, tz = resolve_period_bounds(
        period=period,
        date_from=date_from,
        date_to=date_to,
        tz_name=tz_name,
    )

    chosen_interval = (interval or "daily").strip().lower()
    if chosen_interval not in VALID_INTERVALS:
        raise ValidationError(
            {"interval": "Interval must be one of: daily, weekly, monthly."}
        )

    if chosen_interval == "monthly":
        trunc_fn = TruncMonth("transaction_date", tzinfo=tz)
    elif chosen_interval == "weekly":
        trunc_fn = TruncWeek("transaction_date", tzinfo=tz)
    else:
        trunc_fn = TruncDay("transaction_date", tzinfo=tz)

    zero = Value(ZERO_DECIMAL, output_field=DECIMAL_OUT)
    rows = (
        Transaction.objects.filter(
            user=user,
            is_voided=False,
            wallet_currency__currency=target_currency,
            transaction_date__gte=start_dt,
            transaction_date__lte=end_dt,
        )
        .annotate(bucket=trunc_fn)
        .values("bucket")
        .annotate(
            income=Coalesce(
                Sum(
                    "amount",
                    filter=Q(
                        transaction_type=Transaction.TransactionType.INCOME
                    ),
                ),
                zero,
            ),
            expenses=Coalesce(
                Sum(
                    "amount",
                    filter=Q(
                        transaction_type=Transaction.TransactionType.EXPENSE
                    ),
                ),
                zero,
            ),
        )
        .order_by("bucket")
    )

    bucket_map: dict[str, tuple[Decimal, Decimal]] = {}
    for row in rows:
        b = row["bucket"]
        if b is None:
            continue
        b_local = b.astimezone(tz)
        key = (
            b_local.strftime("%Y-%m")
            if chosen_interval == "monthly"
            else b_local.strftime("%Y-%m-%d")
        )
        bucket_map[key] = (row["income"], row["expenses"])

    points: list[dict[str, Any]] = []
    if chosen_interval == "monthly":
        cursor = start_dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end_limit = end_dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        while cursor <= end_limit:
            key = cursor.strftime("%Y-%m")
            inc, exp = bucket_map.get(key, (ZERO_DECIMAL, ZERO_DECIMAL))
            points.append(
                {
                    "period_label": key,
                    "date": cursor.date().isoformat(),
                    "income": inc,
                    "expenses": exp,
                    "net_cash_flow": inc - exp,
                }
            )
            cursor = _next_month_start(cursor)
    elif chosen_interval == "weekly":
        start_monday = start_dt.date() - timedelta(days=start_dt.date().weekday())
        end_monday = end_dt.date() - timedelta(days=end_dt.date().weekday())
        cursor_date = start_monday
        while cursor_date <= end_monday:
            key = cursor_date.strftime("%Y-%m-%d")
            inc, exp = bucket_map.get(key, (ZERO_DECIMAL, ZERO_DECIMAL))
            points.append(
                {
                    "period_label": key,
                    "date": key,
                    "income": inc,
                    "expenses": exp,
                    "net_cash_flow": inc - exp,
                }
            )
            cursor_date += timedelta(days=7)
    else:
        cursor_date = start_dt.date()
        end_date = end_dt.date()
        while cursor_date <= end_date:
            key = cursor_date.strftime("%Y-%m-%d")
            inc, exp = bucket_map.get(key, (ZERO_DECIMAL, ZERO_DECIMAL))
            points.append(
                {
                    "period_label": key,
                    "date": key,
                    "income": inc,
                    "expenses": exp,
                    "net_cash_flow": inc - exp,
                }
            )
            cursor_date += timedelta(days=1)

    return {
        "currency": target_currency,
        "interval": chosen_interval,
        "period_start": start_dt,
        "period_end": end_dt,
        "points": points,
    }


def get_category_analytics(
    *,
    user: User,
    currency: str | None = None,
    category_type: str | None = None,
    period: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Compute per-category totals and percentages for a single currency and type."""
    target_currency = validate_currency(user, currency)
    target_type = (category_type or Category.CategoryType.EXPENSE).strip().upper()
    if target_type not in Category.CategoryType.values:
        raise ValidationError(
            {"category_type": "category_type must be INCOME or EXPENSE."}
        )

    start_dt, end_dt, _tz = resolve_period_bounds(
        period=period,
        date_from=date_from,
        date_to=date_to,
        tz_name=tz_name,
    )

    zero = Value(ZERO_DECIMAL, output_field=DECIMAL_OUT)
    rows = list(
        Transaction.objects.filter(
            user=user,
            is_voided=False,
            wallet_currency__currency=target_currency,
            transaction_type=target_type,
            transaction_date__gte=start_dt,
            transaction_date__lte=end_dt,
        )
        .values(
            "category_id",
            "category__name",
            "category__system_key",
            "category__icon",
            "category__color",
        )
        .annotate(
            total_amount=Coalesce(Sum("amount"), zero),
            transaction_count=Count("id"),
        )
        .order_by("-total_amount", "category__name")
    )

    grand_total = sum((r["total_amount"] for r in rows), ZERO_DECIMAL)
    categories: list[dict[str, Any]] = []
    for row in rows:
        amount = row["total_amount"]
        if grand_total > Decimal("0"):
            pct = ((amount / grand_total) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        else:
            pct = Decimal("0.00")

        categories.append(
            {
                "category_id": row["category_id"],
                "category_name": row["category__name"],
                "system_key": row["category__system_key"],
                "icon": row["category__icon"],
                "color": row["category__color"],
                "total_amount": amount,
                "transaction_count": row["transaction_count"],
                "percentage": pct,
            }
        )

    return {
        "currency": target_currency,
        "category_type": target_type,
        "period_start": start_dt,
        "period_end": end_dt,
        "total_amount": grand_total,
        "categories": categories,
    }


def _percentage_change(current: Decimal, previous: Decimal) -> Decimal | None:
    if previous == Decimal("0"):
        return Decimal("0.00") if current == Decimal("0") else None
    return (((current - previous) / previous) * Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def get_period_comparison(
    *,
    user: User,
    currency: str | None = None,
    period: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    tz_name: str | None = None,
) -> dict[str, Any]:
    """Compare current period against the immediately preceding equivalent period."""
    target_currency = validate_currency(user, currency)
    start_dt, end_dt, _tz = resolve_period_bounds(
        period=period,
        date_from=date_from,
        date_to=date_to,
        tz_name=tz_name,
    )

    duration = end_dt - start_dt
    prev_end = start_dt - timedelta(microseconds=1)
    prev_start = prev_end - duration

    current_agg = _aggregate_period_totals(
        user=user,
        currency=target_currency,
        start_dt=start_dt,
        end_dt=end_dt,
    )
    previous_agg = _aggregate_period_totals(
        user=user,
        currency=target_currency,
        start_dt=prev_start,
        end_dt=prev_end,
    )

    cur_inc: Decimal = current_agg["total_income"]
    prev_inc: Decimal = previous_agg["total_income"]
    cur_exp: Decimal = current_agg["total_expenses"]
    prev_exp: Decimal = previous_agg["total_expenses"]

    return {
        "currency": target_currency,
        "current_period_start": start_dt,
        "current_period_end": end_dt,
        "previous_period_start": prev_start,
        "previous_period_end": prev_end,
        "current_income": cur_inc,
        "previous_income": prev_inc,
        "current_expenses": cur_exp,
        "previous_expenses": prev_exp,
        "income_percentage_change": _percentage_change(cur_inc, prev_inc),
        "expense_percentage_change": _percentage_change(cur_exp, prev_exp),
        "current_net_cash_flow": cur_inc - cur_exp,
        "previous_net_cash_flow": prev_inc - prev_exp,
    }
