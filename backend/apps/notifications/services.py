"""Centralized idempotent notification services for SALARYFLOW."""

import logging
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Notification

logger = logging.getLogger(__name__)


def sanitize_action_url(action_url: str) -> str:
    """Allow only safe internal relative application routes."""
    if not action_url:
        return ""
    cleaned = action_url.strip()
    if not cleaned.startswith("/") or cleaned.startswith("//"):
        raise ValidationError(
            {"action_url": "Action URL must be a safe internal relative route."}
        )
    if "\\" in cleaned or "\r" in cleaned or "\n" in cleaned:
        raise ValidationError(
            {"action_url": "Action URL contains invalid characters."}
        )
    return cleaned


def _format_decimal_str(value: Decimal, places: str = "0.0001") -> str:
    """Format Decimal safely as a plain string without float conversion."""
    return str(value.quantize(Decimal(places), rounding=ROUND_HALF_UP))


def create_notification(
    *,
    user: Any,
    notification_type: str,
    title_key: str,
    message_key: str,
    event_key: str,
    payload: dict[str, Any] | None = None,
    action_url: str = "",
) -> tuple[Notification | None, bool]:
    """Create a notification idempotently by (user, event_key).

    Returns (notification, created). Duplicate event keys safely return (existing, False).
    """
    if notification_type not in Notification.NotificationType.values:
        raise ValidationError(
            {"notification_type": f"Unsupported notification type: {notification_type}"}
        )

    safe_action_url = sanitize_action_url(action_url)
    safe_payload = payload if isinstance(payload, dict) else {}

    existing = Notification.objects.filter(
        user=user, event_key=event_key
    ).first()
    if existing is not None:
        return existing, False

    try:
        with transaction.atomic():
            notification = Notification.objects.create(
                user=user,
                notification_type=notification_type,
                title_key=title_key,
                message_key=message_key,
                payload=safe_payload,
                action_url=safe_action_url,
                event_key=event_key,
            )
            return notification, True
    except IntegrityError:
        existing_after_race = Notification.objects.filter(
            user=user, event_key=event_key
        ).first()
        if existing_after_race is not None:
            return existing_after_race, False
        raise


def get_unread_notification_count(user: Any) -> int:
    """Return count of non-dismissed unread notifications for the user."""
    return Notification.objects.filter(
        user=user,
        is_read=False,
        is_dismissed=False,
    ).count()


def mark_notification_read(*, notification: Notification) -> Notification:
    """Mark a single notification as read idempotently."""
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])
    return notification


def mark_all_notifications_read(*, user: Any) -> int:
    """Mark all currently visible unread notifications as read for the user."""
    now = timezone.now()
    return Notification.objects.filter(
        user=user,
        is_read=False,
        is_dismissed=False,
    ).update(is_read=True, read_at=now)


def dismiss_notification(*, notification: Notification) -> Notification:
    """Soft-dismiss a notification idempotently while preserving its record."""
    if not notification.is_dismissed:
        notification.is_dismissed = True
        notification.dismissed_at = timezone.now()
        notification.save(update_fields=["is_dismissed", "dismissed_at"])
    return notification


def create_budget_notification(
    *,
    budget: Any,
    spent_amount: Decimal,
    percentage_used: Decimal,
) -> list[Notification]:
    """Evaluate budget thresholds (80%, 100%, >100%) and emit idempotent alerts."""
    created: list[Notification] = []
    period_str = budget.period_start.isoformat()
    currency = budget.wallet_currency.currency
    base_payload = {
        "budget_id": str(budget.id),
        "category_name": budget.category.name,
        "category_system_key": budget.category.system_key or "",
        "currency": currency,
        "budget_amount": _format_decimal_str(budget.amount),
        "spent_amount": _format_decimal_str(spent_amount),
        "budget_percentage": _format_decimal_str(percentage_used, "0.01"),
        "month": budget.period_start.strftime("%Y-%m"),
    }

    thresholds: list[tuple[str, str, str, str]] = []
    if percentage_used >= Decimal("80.00"):
        thresholds.append(
            (
                Notification.NotificationType.BUDGET_WARNING,
                "notifications.events.budgetWarning.title",
                "notifications.events.budgetWarning.message",
                f"budget:{budget.id}:{period_str}:80",
            )
        )
    if percentage_used >= Decimal("100.00"):
        thresholds.append(
            (
                Notification.NotificationType.BUDGET_REACHED,
                "notifications.events.budgetReached.title",
                "notifications.events.budgetReached.message",
                f"budget:{budget.id}:{period_str}:100",
            )
        )
    if percentage_used > Decimal("100.00"):
        thresholds.append(
            (
                Notification.NotificationType.BUDGET_EXCEEDED,
                "notifications.events.budgetExceeded.title",
                "notifications.events.budgetExceeded.message",
                f"budget:{budget.id}:{period_str}:exceeded",
            )
        )

    for notif_type, title_key, message_key, event_key in thresholds:
        notification, was_created = create_notification(
            user=budget.user,
            notification_type=notif_type,
            title_key=title_key,
            message_key=message_key,
            event_key=event_key,
            payload=base_payload,
            action_url="/budgets",
        )
        if was_created and notification is not None:
            created.append(notification)

    return created


def evaluate_budget_alerts_for_transaction(*, tx: Any) -> None:
    """Safely evaluate active budgets matching an expense transaction."""
    if tx.is_voided or tx.transaction_type != "EXPENSE":
        return

    try:
        from apps.budgets.models import Budget
        from apps.budgets.services import attach_budget_progress

        period_start = tx.transaction_date.date().replace(day=1)
        matching_budgets = list(
            Budget.objects.filter(
                user=tx.user,
                wallet_currency_id=tx.wallet_currency_id,
                category_id=tx.category_id,
                period_start=period_start,
                is_active=True,
            ).select_related("user", "wallet_currency", "category")
        )
        if not matching_budgets:
            return

        progress_items = attach_budget_progress(matching_budgets, user=tx.user)
        budget_by_id = {b.id: b for b in matching_budgets}
        for item in progress_items:
            budget = budget_by_id.get(item["id"])
            if budget is not None:
                create_budget_notification(
                    budget=budget,
                    spent_amount=item["spent_amount"],
                    percentage_used=item["percentage_used"],
                )
    except Exception:
        logger.exception("Failed to evaluate budget alerts for transaction %s", tx.id)


def create_recurring_notification(
    *,
    rule: Any,
    execution: Any,
    is_success: bool,
    notify_failure: bool = True,
) -> Notification | None:
    """Emit idempotent notification for a recurring execution outcome."""
    if not is_success and not notify_failure:
        return None

    currency = rule.wallet_currency.currency
    payload = {
        "recurring_rule_id": str(rule.id),
        "execution_id": str(execution.id),
        "transaction_id": str(execution.transaction_id) if execution.transaction_id else "",
        "transaction_type": rule.transaction_type,
        "category_name": rule.category.name,
        "category_system_key": rule.category.system_key or "",
        "amount": _format_decimal_str(rule.amount),
        "currency": currency,
        "error_code": execution.error_code or "",
    }

    if is_success:
        notif_type = Notification.NotificationType.RECURRING_SUCCESS
        if rule.transaction_type == "INCOME":
            title_key = "notifications.events.recurringIncomeSuccess.title"
            message_key = "notifications.events.recurringIncomeSuccess.message"
        else:
            title_key = "notifications.events.recurringExpenseSuccess.title"
            message_key = "notifications.events.recurringExpenseSuccess.message"
        event_key = f"recurring:{execution.id}:success"
        action_url = "/transactions"
    else:
        notif_type = Notification.NotificationType.RECURRING_FAILURE
        title_key = "notifications.events.recurringFailure.title"
        message_key = "notifications.events.recurringFailure.message"
        event_key = f"recurring:{execution.id}:failure"
        action_url = "/recurring"

    try:
        notification, _ = create_notification(
            user=rule.user,
            notification_type=notif_type,
            title_key=title_key,
            message_key=message_key,
            event_key=event_key,
            payload=payload,
            action_url=action_url,
        )
        return notification
    except Exception:
        logger.exception(
            "Failed to create recurring notification for execution %s", execution.id
        )
        return None


def create_savings_notification(
    *,
    goal: Any,
    saved_amount: Decimal,
) -> list[Notification]:
    """Emit idempotent savings goal milestone alerts (25%, 50%, 75%, 100%)."""
    if goal.target_amount <= Decimal("0"):
        return []

    percentage = ((saved_amount / goal.target_amount) * Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    currency = goal.wallet_currency.currency
    created: list[Notification] = []

    for milestone in (25, 50, 75):
        if percentage >= Decimal(str(milestone)):
            payload = {
                "goal_id": str(goal.id),
                "goal_name": goal.name,
                "currency": currency,
                "saved_amount": _format_decimal_str(saved_amount),
                "target_amount": _format_decimal_str(goal.target_amount),
                "milestone": str(milestone),
                "progress_percentage": _format_decimal_str(percentage, "0.01"),
            }
            notification, was_created = create_notification(
                user=goal.user,
                notification_type=Notification.NotificationType.SAVINGS_MILESTONE,
                title_key="notifications.events.savingsMilestone.title",
                message_key="notifications.events.savingsMilestone.message",
                event_key=f"savings:{goal.id}:milestone:{milestone}",
                payload=payload,
                action_url=f"/savings-goals/{goal.id}",
            )
            if was_created and notification is not None:
                created.append(notification)

    if percentage >= Decimal("100.00"):
        payload = {
            "goal_id": str(goal.id),
            "goal_name": goal.name,
            "currency": currency,
            "saved_amount": _format_decimal_str(saved_amount),
            "target_amount": _format_decimal_str(goal.target_amount),
            "milestone": "100",
            "progress_percentage": _format_decimal_str(percentage, "0.01"),
        }
        notification, was_created = create_notification(
            user=goal.user,
            notification_type=Notification.NotificationType.SAVINGS_COMPLETED,
            title_key="notifications.events.savingsCompleted.title",
            message_key="notifications.events.savingsCompleted.message",
            event_key=f"savings:{goal.id}:completed",
            payload=payload,
            action_url=f"/savings-goals/{goal.id}",
        )
        if was_created and notification is not None:
            created.append(notification)

    return created


def evaluate_savings_alerts_for_goal(*, goal: Any) -> None:
    """Safely evaluate savings goal milestones after a contribution."""
    try:
        from apps.savings.services import _calculate_goal_saved_amount

        saved_amount = _calculate_goal_saved_amount(goal)
        create_savings_notification(goal=goal, saved_amount=saved_amount)
    except Exception:
        logger.exception("Failed to evaluate savings alerts for goal %s", goal.id)
