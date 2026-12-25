"""Tests for Wallet models, services, registration integration, API, and backfill."""

import importlib
import uuid
from decimal import Decimal
from unittest.mock import patch
from django.apps import apps as django_apps
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.users.models import User
from apps.wallets.models import Wallet, WalletCurrency
from apps.wallets.services import ensure_wallet_for_user


class WalletModelTests(TestCase):
    """Tests for Wallet and WalletCurrency models and constraints."""

    def setUp(self) -> None:
        self.user = User.objects.create_user(
            email="walletuser@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )

    def test_wallet_creation_with_uuid(self) -> None:
        wallet = Wallet.objects.create(user=self.user)
        self.assertIsInstance(wallet.id, uuid.UUID)
        self.assertEqual(wallet.name, "Main Wallet")
        self.assertEqual(wallet.user, self.user)

    def test_one_wallet_per_user_enforced(self) -> None:
        Wallet.objects.create(user=self.user)
        with self.assertRaises(IntegrityError):
            Wallet.objects.create(user=self.user, name="Second Wallet")

    def test_wallet_currency_creation_and_decimal_precision(self) -> None:
        wallet = Wallet.objects.create(user=self.user)
        wc = WalletCurrency.objects.create(
            wallet=wallet,
            currency="USD",
            opening_balance=Decimal("123456789012.3456"),
        )
        self.assertIsInstance(wc.id, uuid.UUID)
        self.assertEqual(wc.opening_balance, Decimal("123456789012.3456"))
        self.assertTrue(wc.is_active)

    def test_duplicate_currency_rejected(self) -> None:
        wallet = Wallet.objects.create(user=self.user)
        WalletCurrency.objects.create(wallet=wallet, currency="UZS")
        with self.assertRaises(IntegrityError):
            WalletCurrency.objects.create(wallet=wallet, currency="UZS")

    def test_unsupported_currency_rejected_by_validation(self) -> None:
        wallet = Wallet.objects.create(user=self.user)
        wc = WalletCurrency(wallet=wallet, currency="GBP")
        with self.assertRaises(DjangoValidationError):
            wc.full_clean()

    def test_negative_opening_balance_rejected(self) -> None:
        wallet = Wallet.objects.create(user=self.user)
        wc = WalletCurrency(
            wallet=wallet,
            currency="EUR",
            opening_balance=Decimal("-1.0000"),
        )
        with self.assertRaises(DjangoValidationError):
            wc.full_clean()

        with self.assertRaises(IntegrityError):
            WalletCurrency.objects.create(
                wallet=wallet,
                currency="EUR",
                opening_balance=Decimal("-1.0000"),
            )


class WalletServiceAndMigrationTests(TestCase):
    """Tests for ensure_wallet_for_user service and backfill data migration."""

    def test_ensure_wallet_for_user_idempotent_and_uses_preferred_currency(
        self,
    ) -> None:
        user = User.objects.create_user(
            email="service@example.com",
            password="StrongPassword123!",
            preferred_currency="EUR",
        )
        wallet1 = ensure_wallet_for_user(user)
        wallet2 = ensure_wallet_for_user(user)

        self.assertEqual(wallet1.id, wallet2.id)
        self.assertEqual(Wallet.objects.filter(user=user).count(), 1)
        currencies = WalletCurrency.objects.filter(wallet=wallet1)
        self.assertEqual(currencies.count(), 1)
        self.assertEqual(currencies.first().currency, "EUR")
        self.assertEqual(currencies.first().opening_balance, Decimal("0.0000"))

    def test_backfill_migration_creates_missing_wallets_without_duplicating(
        self,
    ) -> None:
        migration_module = importlib.import_module(
            "apps.wallets.migrations.0002_backfill_user_wallets"
        )
        user_without_wallet = User.objects.create_user(
            email="legacy@example.com",
            password="StrongPassword123!",
            preferred_currency="RUB",
        )
        user_with_wallet = User.objects.create_user(
            email="existing@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        existing_wallet = ensure_wallet_for_user(user_with_wallet)

        migration_module.backfill_wallets(django_apps, None)

        self.assertTrue(Wallet.objects.filter(user=user_without_wallet).exists())
        legacy_wallet = Wallet.objects.get(user=user_without_wallet)
        self.assertEqual(
            legacy_wallet.currencies.get().currency,
            "RUB",
        )
        self.assertEqual(Wallet.objects.filter(user=user_with_wallet).count(), 1)
        self.assertEqual(
            WalletCurrency.objects.filter(wallet=existing_wallet).count(), 1
        )


class WalletIntegrationAndAPITests(APITestCase):
    """Tests for registration wallet provisioning and Wallet REST API."""

    def setUp(self) -> None:
        cache.clear()
        self.register_url = reverse("users:auth-register")
        self.wallet_url = reverse("wallets:wallet-detail")
        self.currency_create_url = reverse("wallets:wallet-currency-create")

    def test_registration_creates_wallet_and_default_currency(self) -> None:
        res = self.client.post(
            self.register_url,
            {
                "email": "newuser@example.com",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "first_name": "New",
                "last_name": "User",
                "preferred_currency": "USD",
            },
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="newuser@example.com")
        self.assertTrue(Wallet.objects.filter(user=user).exists())
        self.assertEqual(user.wallet.currencies.get().currency, "USD")

    def test_registration_rolls_back_user_if_wallet_creation_fails(self) -> None:
        with patch(
            "apps.users.serializers.ensure_wallet_for_user",
            side_effect=RuntimeError("Simulated wallet failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    self.register_url,
                    {
                        "email": "rollback@example.com",
                        "password": "StrongPassword123!",
                        "password_confirm": "StrongPassword123!",
                        "first_name": "Roll",
                        "last_name": "Back",
                    },
                    format="json",
                    HTTP_X_CLIENT_TYPE="mobile",
                )
        self.assertFalse(User.objects.filter(email="rollback@example.com").exists())

    def test_wallet_endpoints_require_authentication(self) -> None:
        self.assertEqual(
            self.client.get(self.wallet_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(self.wallet_url, {"name": "X"}).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post(
                self.currency_create_url, {"currency": "USD"}
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_wallet_retrieval_rename_and_prevent_extra_wallet_creation(self) -> None:
        user = User.objects.create_user(
            email="owner@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        self.client.force_authenticate(user=user)

        get_res = self.client.get(self.wallet_url)
        self.assertEqual(get_res.status_code, status.HTTP_200_OK)
        self.assertEqual(get_res.data["name"], "Main Wallet")
        self.assertEqual(len(get_res.data["currencies"]), 1)
        self.assertEqual(get_res.data["currencies"][0]["currency"], "UZS")
        self.assertEqual(
            get_res.data["currencies"][0]["opening_balance"], "0.0000"
        )

        patch_res = self.client.patch(
            self.wallet_url,
            {"name": "Personal Salary Wallet"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["name"], "Personal Salary Wallet")

        ownership_res = self.client.patch(
            self.wallet_url,
            {"user": str(uuid.uuid4())},
            format="json",
        )
        self.assertEqual(ownership_res.status_code, status.HTTP_400_BAD_REQUEST)

        post_res = self.client.post(
            self.wallet_url,
            {"name": "Second Wallet"},
            format="json",
        )
        self.assertEqual(
            post_res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
        )

    def test_add_update_and_isolate_wallet_currencies(self) -> None:
        user1 = User.objects.create_user(
            email="user1@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        user2 = User.objects.create_user(
            email="user2@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        user2_wallet = ensure_wallet_for_user(user2)
        user2_currency = user2_wallet.currencies.first()

        self.client.force_authenticate(user=user1)

        add_usd = self.client.post(
            self.currency_create_url,
            {"currency": "USD", "opening_balance": "250.5000"},
            format="json",
        )
        self.assertEqual(add_usd.status_code, status.HTTP_201_CREATED)
        self.assertEqual(add_usd.data["currency"], "USD")
        self.assertEqual(add_usd.data["opening_balance"], "250.5000")
        usd_id = add_usd.data["id"]

        dup_usd = self.client.post(
            self.currency_create_url,
            {"currency": "USD"},
            format="json",
        )
        self.assertEqual(dup_usd.status_code, status.HTTP_400_BAD_REQUEST)

        unsupported = self.client.post(
            self.currency_create_url,
            {"currency": "GBP"},
            format="json",
        )
        self.assertEqual(unsupported.status_code, status.HTTP_400_BAD_REQUEST)

        detail_url = reverse(
            "wallets:wallet-currency-detail", kwargs={"currency_id": usd_id}
        )
        upd_res = self.client.patch(
            detail_url,
            {"opening_balance": "300.0000", "is_active": False},
            format="json",
        )
        self.assertEqual(upd_res.status_code, status.HTTP_200_OK)
        self.assertEqual(upd_res.data["opening_balance"], "300.0000")
        self.assertFalse(upd_res.data["is_active"])

        neg_res = self.client.patch(
            detail_url,
            {"opening_balance": "-10.0000"},
            format="json",
        )
        self.assertEqual(neg_res.status_code, status.HTTP_400_BAD_REQUEST)

        other_url = reverse(
            "wallets:wallet-currency-detail",
            kwargs={"currency_id": str(user2_currency.id)},
        )
        forbidden_res = self.client.patch(
            other_url,
            {"opening_balance": "999.0000"},
            format="json",
        )
        self.assertEqual(forbidden_res.status_code, status.HTTP_404_NOT_FOUND)
