"""Backfill a Main Wallet and default currency for existing users."""

from decimal import Decimal
from django.conf import settings
from django.db import migrations

SUPPORTED_CURRENCIES = {"UZS", "USD", "EUR", "RUB"}


def backfill_wallets(apps, _schema_editor) -> None:
    app_label, model_name = settings.AUTH_USER_MODEL.split(".")
    User = apps.get_model(app_label, model_name)
    Wallet = apps.get_model("wallets", "Wallet")
    WalletCurrency = apps.get_model("wallets", "WalletCurrency")

    for user in User.objects.all().iterator():
        wallet, _created = Wallet.objects.get_or_create(
            user_id=user.id,
            defaults={"name": "Main Wallet"},
        )
        default_currency = (
            user.preferred_currency
            if getattr(user, "preferred_currency", None) in SUPPORTED_CURRENCIES
            else "UZS"
        )
        WalletCurrency.objects.get_or_create(
            wallet_id=wallet.id,
            currency=default_currency,
            defaults={
                "opening_balance": Decimal("0.0000"),
                "is_active": True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("wallets", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(backfill_wallets, migrations.RunPython.noop),
    ]
