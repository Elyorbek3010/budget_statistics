"""Domain services for wallet provisioning and currency management."""

from decimal import Decimal
from django.db import IntegrityError, transaction
from rest_framework.exceptions import ValidationError
from apps.users.models import User
from .models import Wallet, WalletCurrency


def ensure_wallet_for_user(user: User) -> Wallet:
    """Ensure the user has their single main wallet and default preferred currency."""
    with transaction.atomic():
        wallet, _created = Wallet.objects.get_or_create(
            user=user,
            defaults={"name": "Main Wallet"},
        )
        default_currency = (
            user.preferred_currency
            if user.preferred_currency in WalletCurrency.Currency.values
            else WalletCurrency.Currency.UZS
        )
        WalletCurrency.objects.get_or_create(
            wallet=wallet,
            currency=default_currency,
            defaults={
                "opening_balance": Decimal("0.0000"),
                "is_active": True,
            },
        )
        return wallet


def add_currency_to_wallet(
    wallet: Wallet,
    currency: str,
    opening_balance: Decimal = Decimal("0.0000"),
) -> WalletCurrency:
    """Add a supported currency balance entry to an existing wallet."""
    if currency not in WalletCurrency.Currency.values:
        raise ValidationError({"currency": "Unsupported currency code."})
    if opening_balance < Decimal("0.0000"):
        raise ValidationError(
            {"opening_balance": "Opening balance must be non-negative."}
        )

    try:
        with transaction.atomic():
            return WalletCurrency.objects.create(
                wallet=wallet,
                currency=currency,
                opening_balance=opening_balance,
                is_active=True,
            )
    except IntegrityError as exc:
        raise ValidationError(
            {"currency": f"{currency} already exists in this wallet."}
        ) from exc


def update_wallet_currency(
    wallet_currency: WalletCurrency,
    opening_balance: Decimal | None = None,
    is_active: bool | None = None,
) -> WalletCurrency:
    """Update opening balance or active status on a wallet currency entry.

    Once any transaction (active or voided) exists for this WalletCurrency,
    opening_balance becomes immutable.
    """
    with transaction.atomic():
        locked_wc = WalletCurrency.objects.select_for_update().get(
            id=wallet_currency.id
        )
        update_fields: list[str] = ["updated_at"]

        if opening_balance is not None:
            if opening_balance < Decimal("0.0000"):
                raise ValidationError(
                    {"opening_balance": "Opening balance must be non-negative."}
                )
            if (
                opening_balance != locked_wc.opening_balance
                and locked_wc.transactions.exists()
            ):
                raise ValidationError(
                    {
                        "opening_balance": (
                            "Opening balance cannot be changed after transactions "
                            "have been recorded for this currency."
                        )
                    }
                )
            locked_wc.opening_balance = opening_balance
            update_fields.append("opening_balance")

        if is_active is not None:
            locked_wc.is_active = is_active
            update_fields.append("is_active")

        locked_wc.save(update_fields=update_fields)
        return locked_wc
