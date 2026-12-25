"""Domain services for savings goals and allocation entries."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from django.db import transaction
from django.db.models import DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.users.models import User
from apps.wallets.models import WalletCurrency
from .models import SavingsGoal, SavingsGoalEntry

ZERO_DECIMAL = Decimal("0.0000")
DECIMAL_OUT = DecimalField(max_digits=20, decimal_places=4)


def _calculate_goal_saved_amount(goal: SavingsGoal) -> Decimal:
    zero = Value(ZERO_DECIMAL, output_field=DECIMAL_OUT)
    agg = SavingsGoalEntry.objects.filter(
        savings_goal=goal,
        is_voided=False,
    ).aggregate(
        contributions=Coalesce(
            Sum(
                "amount",
                filter=Q(entry_type=SavingsGoalEntry.EntryType.CONTRIBUTION),
            ),
            zero,
        ),
        withdrawals=Coalesce(
            Sum(
                "amount",
                filter=Q(entry_type=SavingsGoalEntry.EntryType.WITHDRAWAL),
            ),
            zero,
        ),
    )
    return agg["contributions"] - agg["withdrawals"]


def _derive_goal_status(goal: SavingsGoal, saved_amount: Decimal) -> str:
    if goal.is_archived:
        return "ARCHIVED"
    if saved_amount >= goal.target_amount:
        return "COMPLETED"
    return "ACTIVE"


def create_savings_goal(
    *,
    user: User,
    wallet_currency_id: Any,
    name: str,
    target_amount: Decimal,
    description: str = "",
    target_date: date | None = None,
) -> SavingsGoal:
    """Create a savings goal in one of the user's wallet currencies."""
    wallet_currency = (
        WalletCurrency.objects.select_related("wallet")
        .filter(id=wallet_currency_id, wallet__user=user)
        .first()
    )
    if wallet_currency is None:
        raise ValidationError(
            {"wallet_currency": "Wallet currency not found in your wallet."}
        )
    if target_amount <= ZERO_DECIMAL:
        raise ValidationError(
            {"target_amount": "Target amount must be greater than zero."}
        )

    return SavingsGoal.objects.create(
        user=user,
        wallet_currency=wallet_currency,
        name=name.strip(),
        description=description.strip(),
        target_amount=target_amount,
        target_date=target_date,
    )


def update_savings_goal(
    *,
    goal: SavingsGoal,
    name: str | None = None,
    description: str | None = None,
    target_amount: Decimal | None = None,
    target_date: date | None = None,
    target_date_provided: bool = False,
    is_archived: bool | None = None,
) -> SavingsGoal:
    """Update mutable fields on a savings goal (currency remains immutable)."""
    update_fields: list[str] = ["updated_at"]
    if name is not None:
        goal.name = name.strip()
        update_fields.append("name")
    if description is not None:
        goal.description = description.strip()
        update_fields.append("description")
    if target_amount is not None:
        if target_amount <= ZERO_DECIMAL:
            raise ValidationError(
                {"target_amount": "Target amount must be greater than zero."}
            )
        goal.target_amount = target_amount
        update_fields.append("target_amount")
    if target_date_provided:
        goal.target_date = target_date
        update_fields.append("target_date")
    if is_archived is not None:
        goal.is_archived = is_archived
        update_fields.append("is_archived")

    with transaction.atomic():
        goal.save(update_fields=update_fields)
    return goal


def archive_savings_goal(goal: SavingsGoal) -> SavingsGoal:
    """Archive a savings goal without physically deleting it."""
    if not goal.is_archived:
        goal.is_archived = True
        goal.save(update_fields=["is_archived", "updated_at"])
    return goal


def create_goal_entry(
    *,
    goal: SavingsGoal,
    user: User,
    entry_type: str,
    amount: Decimal,
    entry_date: date,
    description: str = "",
) -> SavingsGoalEntry:
    """Record a contribution or withdrawal entry with row-level locking."""
    if amount <= ZERO_DECIMAL:
        raise ValidationError({"amount": "Amount must be greater than zero."})

    with transaction.atomic():
        locked_goal = SavingsGoal.objects.select_for_update().get(
            id=goal.id, user=user
        )
        if locked_goal.is_archived:
            raise ValidationError(
                "Archived goals cannot receive new contributions or withdrawals."
            )

        if entry_type == SavingsGoalEntry.EntryType.WITHDRAWAL:
            current_saved = _calculate_goal_saved_amount(locked_goal)
            if amount > current_saved:
                raise ValidationError(
                    {
                        "amount": (
                            "Withdrawal amount cannot exceed the goal's current saved amount."
                        )
                    }
                )

        entry = SavingsGoalEntry.objects.create(
            savings_goal=locked_goal,
            entry_type=entry_type,
            amount=amount,
            entry_date=entry_date,
            description=description.strip(),
        )
        if entry_type == SavingsGoalEntry.EntryType.CONTRIBUTION:
            from apps.notifications.services import (
                evaluate_savings_alerts_for_goal,
            )

            evaluate_savings_alerts_for_goal(goal=locked_goal)
        return entry


def void_goal_entry(
    *,
    goal: SavingsGoal,
    entry: SavingsGoalEntry,
    user: User,
) -> SavingsGoalEntry:
    """Void a goal entry while ensuring accumulated savings never become negative."""
    with transaction.atomic():
        locked_goal = SavingsGoal.objects.select_for_update().get(
            id=goal.id, user=user
        )
        locked_entry = SavingsGoalEntry.objects.select_for_update().get(
            id=entry.id, savings_goal=locked_goal
        )
        if locked_entry.is_voided:
            raise ValidationError("Savings goal entry is already voided.")

        if locked_entry.entry_type == SavingsGoalEntry.EntryType.CONTRIBUTION:
            current_saved = _calculate_goal_saved_amount(locked_goal)
            if current_saved - locked_entry.amount < ZERO_DECIMAL:
                raise ValidationError(
                    "Cannot void this contribution because existing withdrawals would make the goal balance negative."
                )

        locked_entry.is_voided = True
        locked_entry.voided_at = timezone.now()
        locked_entry.save(
            update_fields=["is_voided", "voided_at", "updated_at"]
        )
        return locked_entry


def attach_goal_progress(goals: list[SavingsGoal]) -> list[dict[str, Any]]:
    """Compute saved_amount, remaining_amount, progress_percentage, and status in one query."""
    if not goals:
        return []

    goal_ids = [g.id for g in goals]
    zero = Value(ZERO_DECIMAL, output_field=DECIMAL_OUT)
    rows = (
        SavingsGoalEntry.objects.filter(
            savings_goal_id__in=goal_ids,
            is_voided=False,
        )
        .values("savings_goal_id")
        .annotate(
            contributions=Coalesce(
                Sum(
                    "amount",
                    filter=Q(
                        entry_type=SavingsGoalEntry.EntryType.CONTRIBUTION
                    ),
                ),
                zero,
            ),
            withdrawals=Coalesce(
                Sum(
                    "amount",
                    filter=Q(
                        entry_type=SavingsGoalEntry.EntryType.WITHDRAWAL
                    ),
                ),
                zero,
            ),
        )
    )

    saved_map: dict[Any, Decimal] = {
        row["savings_goal_id"]: row["contributions"] - row["withdrawals"]
        for row in rows
    }

    results: list[dict[str, Any]] = []
    for goal in goals:
        saved_amount = saved_map.get(goal.id, ZERO_DECIMAL)
        remaining_amount = goal.target_amount - saved_amount
        progress_percentage = (
            (saved_amount / goal.target_amount) * Decimal("100")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        results.append(
            {
                "id": goal.id,
                "wallet_currency": goal.wallet_currency_id,
                "currency": goal.wallet_currency.currency,
                "name": goal.name,
                "description": goal.description,
                "target_amount": goal.target_amount,
                "saved_amount": saved_amount,
                "remaining_amount": remaining_amount,
                "progress_percentage": progress_percentage,
                "target_date": goal.target_date,
                "is_archived": goal.is_archived,
                "status": _derive_goal_status(goal, saved_amount),
                "created_at": goal.created_at,
                "updated_at": goal.updated_at,
            }
        )

    return results
