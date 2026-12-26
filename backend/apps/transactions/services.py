"""Domain services for transaction ledger operations and balance calculation."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from django.db import transaction as db_transaction
from django.db.models import DecimalField, Exists, F, OuterRef, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.categories.models import Category
from apps.users.models import User
from apps.wallets.models import Wallet, WalletCurrency
from .models import Transaction


def _validate_transaction_rules(
    *,
    user: User,
    wallet_currency: WalletCurrency,
    category: Category,
    transaction_type: str,
    income_classification: str | None,
    amount: Decimal,
    require_active_category: bool = True,
) -> None:
    if wallet_currency.wallet.user_id != user.id:
        raise ValidationError(
            {"wallet_currency": "Wallet currency does not belong to your wallet."}
        )

    if category.user_id is not None and category.user_id != user.id:
        raise ValidationError(
            {"category": "Category is not accessible for your account."}
        )

    if require_active_category and not category.is_active:
        raise ValidationError(
            {"category": "Inactive categories cannot be used for new transactions."}
        )

    if category.category_type != transaction_type:
        raise ValidationError(
            {
                "category": (
                    f"Category type '{category.category_type}' does not match "
                    f"transaction type '{transaction_type}'."
                )
            }
        )

    if amount <= Decimal("0.0000"):
        raise ValidationError({"amount": "Amount must be greater than zero."})

    if transaction_type == Transaction.TransactionType.EXPENSE:
        if income_classification is not None:
            raise ValidationError(
                {
                    "income_classification": (
                        "Income classification must be null for EXPENSE transactions."
                    )
                }
            )
    elif transaction_type == Transaction.TransactionType.INCOME:
        if (
            income_classification
            not in Transaction.IncomeClassification.values
        ):
            raise ValidationError(
                {
                    "income_classification": (
                        "Income transactions require classification: FIXED, VARIABLE, or OTHER."
                    )
                }
            )
    else:
        raise ValidationError(
            {"transaction_type": "Invalid transaction type."}
        )


def create_transaction(
    *,
    user: User,
    wallet_currency_id: Any,
    category: Category,
    transaction_type: str,
    amount: Decimal,
    transaction_date: datetime,
    income_classification: str | None = None,
    description: str = "",
) -> Transaction:
    """Create a validated income or expense transaction under row-level locking."""
    with db_transaction.atomic():
        wallet_currency = (
            WalletCurrency.objects.select_for_update()
            .select_related("wallet")
            .filter(id=wallet_currency_id, wallet__user=user)
            .first()
        )
        if wallet_currency is None:
            raise ValidationError(
                {"wallet_currency": "Wallet currency not found in your wallet."}
            )

        _validate_transaction_rules(
            user=user,
            wallet_currency=wallet_currency,
            category=category,
            transaction_type=transaction_type,
            income_classification=income_classification,
            amount=amount,
            require_active_category=True,
        )

        created_tx = Transaction.objects.create(
            user=user,
            wallet_currency=wallet_currency,
            category=category,
            transaction_type=transaction_type,
            income_classification=income_classification,
            amount=amount,
            description=description.strip(),
            transaction_date=transaction_date,
        )
        from apps.notifications.services import (
            evaluate_budget_alerts_for_transaction,
        )

        evaluate_budget_alerts_for_transaction(tx=created_tx)
        return created_tx


def update_transaction(
    *,
    tx: Transaction,
    user: User,
    wallet_currency_id: Any | None = None,
    category: Category | None = None,
    transaction_type: str | None = None,
    income_classification: str | None = None,
    income_classification_provided: bool = False,
    amount: Decimal | None = None,
    description: str | None = None,
    transaction_date: datetime | None = None,
) -> Transaction:
    """Update a non-voided transaction with full financial validation."""
    with db_transaction.atomic():
        locked_tx = (
            Transaction.objects.select_for_update()
            .select_related("wallet_currency__wallet", "category")
            .get(id=tx.id, user=user)
        )
        if locked_tx.is_voided:
            raise ValidationError("Voided transactions cannot be modified.")

        target_wc = locked_tx.wallet_currency
        if (
            wallet_currency_id is not None
            and str(wallet_currency_id) != str(locked_tx.wallet_currency_id)
        ):
            target_wc = (
                WalletCurrency.objects.select_for_update()
                .select_related("wallet")
                .filter(id=wallet_currency_id, wallet__user=user)
                .first()
            )
            if target_wc is None:
                raise ValidationError(
                    {"wallet_currency": "Wallet currency not found in your wallet."}
                )

        category_changed = (
            category is not None and category.id != locked_tx.category_id
        )
        target_category = category if category is not None else locked_tx.category
        target_type = (
            transaction_type
            if transaction_type is not None
            else locked_tx.transaction_type
        )

        if income_classification_provided:
            target_classification = income_classification
        elif target_type == Transaction.TransactionType.EXPENSE:
            target_classification = None
        else:
            target_classification = locked_tx.income_classification

        target_amount = amount if amount is not None else locked_tx.amount
        target_date = (
            transaction_date
            if transaction_date is not None
            else locked_tx.transaction_date
        )
        target_desc = (
            description.strip()
            if description is not None
            else locked_tx.description
        )

        _validate_transaction_rules(
            user=user,
            wallet_currency=target_wc,
            category=target_category,
            transaction_type=target_type,
            income_classification=target_classification,
            amount=target_amount,
            require_active_category=category_changed,
        )

        locked_tx.wallet_currency = target_wc
        locked_tx.category = target_category
        locked_tx.transaction_type = target_type
        locked_tx.income_classification = target_classification
        locked_tx.amount = target_amount
        locked_tx.transaction_date = target_date
        locked_tx.description = target_desc
        locked_tx.save()
        from apps.notifications.services import (
            evaluate_budget_alerts_for_transaction,
        )

        evaluate_budget_alerts_for_transaction(tx=locked_tx)
        return locked_tx


def void_transaction(*, tx: Transaction, user: User) -> Transaction:
    """Soft-delete a transaction by marking it voided."""
    with db_transaction.atomic():
        locked_tx = Transaction.objects.select_for_update().get(
            id=tx.id, user=user
        )
        if locked_tx.is_voided:
            raise ValidationError("Transaction is already voided.")
        locked_tx.is_voided = True
        locked_tx.voided_at = timezone.now()
        locked_tx.save(update_fields=["is_voided", "voided_at", "updated_at"])
        return locked_tx


def calculate_currency_balance(wallet_currency: WalletCurrency) -> Decimal:
    """Calculate current balance for a single WalletCurrency via DB aggregation."""
    zero = Value(
        Decimal("0.0000"),
        output_field=DecimalField(max_digits=20, decimal_places=4),
    )
    totals = Transaction.objects.filter(
        wallet_currency=wallet_currency,
        is_voided=False,
    ).aggregate(
        total_income=Coalesce(
            Sum(
                "amount",
                filter=Q(transaction_type=Transaction.TransactionType.INCOME),
            ),
            zero,
        ),
        total_expense=Coalesce(
            Sum(
                "amount",
                filter=Q(transaction_type=Transaction.TransactionType.EXPENSE),
            ),
            zero,
        ),
    )
    return (
        wallet_currency.opening_balance
        + totals["total_income"]
        - totals["total_expense"]
    )


def get_wallet_currencies_with_balances(wallet: Wallet) -> list[WalletCurrency]:
    """Return all WalletCurrency rows for a wallet annotated with current_balance."""
    zero = Value(
        Decimal("0.0000"),
        output_field=DecimalField(max_digits=20, decimal_places=4),
    )
    return list(
        WalletCurrency.objects.filter(wallet=wallet)
        .annotate(
            total_income=Coalesce(
                Sum(
                    "transactions__amount",
                    filter=Q(
                        transactions__transaction_type=Transaction.TransactionType.INCOME,
                        transactions__is_voided=False,
                    ),
                ),
                zero,
            ),
            total_expense=Coalesce(
                Sum(
                    "transactions__amount",
                    filter=Q(
                        transactions__transaction_type=Transaction.TransactionType.EXPENSE,
                        transactions__is_voided=False,
                    ),
                ),
                zero,
            ),
        )
        .annotate(
            annotated_current_balance=F("opening_balance")
            + F("total_income")
            - F("total_expense"),
            annotated_opening_balance_editable=~Exists(
                Transaction.objects.filter(wallet_currency=OuterRef("pk"))
            ),
        )
        .order_by("currency")
    )
