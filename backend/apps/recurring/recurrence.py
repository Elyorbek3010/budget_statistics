"""Timezone-aware recurrence calculation utilities."""

import calendar
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from rest_framework.exceptions import ValidationError


def validate_timezone_name(timezone_name: str) -> ZoneInfo:
    """Validate and return a ZoneInfo object for an IANA timezone name."""
    if not timezone_name or not isinstance(timezone_name, str):
        raise ValidationError({"timezone_name": "A valid IANA timezone is required."})
    try:
        return ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError(
            {"timezone_name": f"Unknown timezone '{timezone_name}'."}
        ) from exc


def combine_local_datetime(local_date: date, local_time: time, tz: ZoneInfo) -> datetime:
    """Combine a local date and time in tz and return a UTC-aware datetime."""
    naive = datetime.combine(local_date, local_time)
    aware_local = naive.replace(tzinfo=tz)
    return aware_local.astimezone(timezone.utc)


def _clamp_month_day(year: int, month: int, day_of_month: int) -> date:
    """Return a date in (year, month) clamped to the last valid day of that month."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day_of_month, last_day))


def _add_months(year: int, month: int, delta_months: int) -> tuple[int, int]:
    """Advance (year, month) by delta_months."""
    total_months = (year * 12 + (month - 1)) + delta_months
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    return new_year, new_month


def compute_first_run_at(
    *,
    frequency: str,
    interval: int,
    start_date: date,
    start_time: time,
    timezone_name: str,
    weekday: int | None = None,
    day_of_month: int | None = None,
) -> datetime:
    """Compute the first scheduled UTC datetime on or after start_date."""
    tz = validate_timezone_name(timezone_name)

    if frequency == "DAILY":
        first_date = start_date
    elif frequency == "WEEKLY":
        target_weekday = start_date.weekday() if weekday is None else weekday
        days_ahead = (target_weekday - start_date.weekday()) % 7
        first_date = start_date + timedelta(days=days_ahead)
    elif frequency == "MONTHLY":
        target_day = start_date.day if day_of_month is None else day_of_month
        candidate = _clamp_month_day(start_date.year, start_date.month, target_day)
        if candidate < start_date:
            next_year, next_month = _add_months(start_date.year, start_date.month, 1)
            candidate = _clamp_month_day(next_year, next_month, target_day)
        first_date = candidate
    else:
        raise ValidationError({"frequency": "Unsupported recurrence frequency."})

    return combine_local_datetime(first_date, start_time, tz)


def calculate_next_run(
    *,
    frequency: str,
    interval: int,
    current_scheduled_at: datetime,
    start_time: time,
    timezone_name: str,
    weekday: int | None = None,
    day_of_month: int | None = None,
) -> datetime:
    """Compute the next scheduled UTC datetime after current_scheduled_at."""
    tz = validate_timezone_name(timezone_name)
    local_current = current_scheduled_at.astimezone(tz)
    current_date = local_current.date()

    if frequency == "DAILY":
        next_date = current_date + timedelta(days=interval)
    elif frequency == "WEEKLY":
        next_date = current_date + timedelta(weeks=interval)
        if weekday is not None and next_date.weekday() != weekday:
            days_ahead = (weekday - next_date.weekday()) % 7
            next_date = next_date + timedelta(days=days_ahead)
    elif frequency == "MONTHLY":
        target_day = current_date.day if day_of_month is None else day_of_month
        next_year, next_month = _add_months(
            current_date.year, current_date.month, interval
        )
        next_date = _clamp_month_day(next_year, next_month, target_day)
    else:
        raise ValidationError({"frequency": "Unsupported recurrence frequency."})

    return combine_local_datetime(next_date, start_time, tz)


def calculate_next_run_after(
    *,
    frequency: str,
    interval: int,
    anchor_scheduled_at: datetime,
    after_dt: datetime,
    start_time: time,
    timezone_name: str,
    weekday: int | None = None,
    day_of_month: int | None = None,
) -> datetime:
    """Find the earliest occurrence strictly after after_dt without catching up missed runs."""
    candidate = anchor_scheduled_at
    if candidate > after_dt:
        return candidate

    tz = validate_timezone_name(timezone_name)
    if frequency == "DAILY":
        delta_days = (after_dt.astimezone(tz).date() - candidate.astimezone(tz).date()).days
        if delta_days > interval:
            jumps = (delta_days // interval) - 1
            if jumps > 0:
                jumped_date = candidate.astimezone(tz).date() + timedelta(days=jumps * interval)
                candidate = combine_local_datetime(jumped_date, start_time, tz)
    elif frequency == "WEEKLY":
        delta_days = (after_dt.astimezone(tz).date() - candidate.astimezone(tz).date()).days
        step_days = interval * 7
        if delta_days > step_days:
            jumps = (delta_days // step_days) - 1
            if jumps > 0:
                jumped_date = candidate.astimezone(tz).date() + timedelta(days=jumps * step_days)
                candidate = combine_local_datetime(jumped_date, start_time, tz)
    elif frequency == "MONTHLY":
        after_local = after_dt.astimezone(tz).date()
        cand_local = candidate.astimezone(tz).date()
        months_diff = (after_local.year - cand_local.year) * 12 + (
            after_local.month - cand_local.month
        )
        if months_diff > interval:
            jumps = (months_diff // interval) - 1
            if jumps > 0:
                target_day = cand_local.day if day_of_month is None else day_of_month
                ny, nm = _add_months(cand_local.year, cand_local.month, jumps * interval)
                candidate = combine_local_datetime(
                    _clamp_month_day(ny, nm, target_day), start_time, tz
                )

    while candidate <= after_dt:
        candidate = calculate_next_run(
            frequency=frequency,
            interval=interval,
            current_scheduled_at=candidate,
            start_time=start_time,
            timezone_name=timezone_name,
            weekday=weekday,
            day_of_month=day_of_month,
        )
    return candidate
