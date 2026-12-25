"""Tests for Budget models, services, thresholds, isolation, and REST API."""

from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.budgets.models import Budget
from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction, void_transaction
from apps.users.models import User
from apps.wallets.services import add_currency_to_wallet, ensure_wallet_for_user


class BudgetTests(APITestCase):
    """Comprehensive tests for monthly category budgets."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="b1@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        self.user2 = User.objects.create_user(
            email="b2@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        self.w1 = ensure_wallet_for_user(self.user1)
        self.wc1_uzs = self.w1.currencies.get(currency="UZS")
        self.wc1_usd = add_currency_to_wallet(self.w1, "USD")

        self.w2 = ensure_wallet_for_user(self.user2)
        self.wc2_usd = self.w2.currencies.get(currency="USD")

        self.exp_food = Category.objects.get(system_key="expense_food")
        self.inc_salary = Category.objects.get(system_key="income_salary")
        self.user2_cat = Category.objects.create(
            user=self.user2,
            name="User2 Budget Cat",
            category_type=Category.CategoryType.EXPENSE,
        )
        self.list_create_url = reverse("budgets:budget-list-create")

    def test_budget_model_constraints(self) -> None:
        b = Budget.objects.create(
            user=self.user1,
            wallet_currency=self.wc1_uzs,
            category=self.exp_food,
            amount=Decimal("1000000.0000"),
            period_start=date(2026, 12, 1),
        )
        self.assertIsNotNone(b.id)

        # Duplicate rejected
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Budget.objects.create(
                    user=self.user1,
                    wallet_currency=self.wc1_uzs,
                    category=self.exp_food,
                    amount=Decimal("500000.0000"),
                    period_start=date(2026, 12, 1),
                )

        # Non-first-of-month rejected
        bad_day = Budget(
            user=self.user1,
            wallet_currency=self.wc1_usd,
            category=self.exp_food,
            amount=Decimal("100.0000"),
            period_start=date(2026, 12, 15),
        )
        with self.assertRaises(DjangoValidationError):
            bad_day.full_clean()

        # Non-positive amount rejected
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Budget.objects.create(
                    user=self.user1,
                    wallet_currency=self.wc1_usd,
                    category=self.exp_food,
                    amount=Decimal("0.0000"),
                    period_start=date(2026, 12, 1),
                )

    def test_budget_creation_validation_rules(self) -> None:
        self.client.force_authenticate(user=self.user1)

        # Income category rejected
        res_inc = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.inc_salary.id),
                "amount": "100000.0000",
                "month": "2026-12",
            },
            format="json",
        )
        self.assertEqual(res_inc.status_code, status.HTTP_400_BAD_REQUEST)

        # Another user's wallet_currency rejected
        res_wc = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc2_usd.id),
                "category": str(self.exp_food.id),
                "amount": "100.0000",
                "month": "2026-12",
            },
            format="json",
        )
        self.assertEqual(res_wc.status_code, status.HTTP_400_BAD_REQUEST)

        # Another user's custom category rejected
        res_cat = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.user2_cat.id),
                "amount": "100.0000",
                "month": "2026-12",
            },
            format="json",
        )
        self.assertEqual(res_cat.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid creation
        res_ok = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.exp_food.id),
                "amount": "1000.0000",
                "month": "2026-12",
            },
            format="json",
        )
        self.assertEqual(res_ok.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_ok.data["status"], "NORMAL")

        # Duplicate via API rejected
        res_dup = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.exp_food.id),
                "amount": "2000.0000",
                "month": "2026-12",
            },
            format="json",
        )
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)

    def test_budget_progress_thresholds_void_exclusion_and_isolation(self) -> None:
        self.client.force_authenticate(user=self.user1)
        res = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.exp_food.id),
                "amount": "1000.0000",
                "month": "2026-12",
            },
            format="json",
        )
        budget_id = res.data["id"]
        detail_url = reverse(
            "budgets:budget-detail", kwargs={"budget_id": budget_id}
        )

        # 800 spent -> 80.00% -> WARNING
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.exp_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("800.0000"),
            transaction_date=datetime(2026, 12, 10, 12, 0, tzinfo=dt_timezone.utc),
        )
        # Voided transaction must be excluded
        v_tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.exp_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("500.0000"),
            transaction_date=datetime(2026, 12, 11, 12, 0, tzinfo=dt_timezone.utc),
        )
        void_transaction(tx=v_tx, user=self.user1)

        # Previous month transaction must be excluded
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.exp_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("500.0000"),
            transaction_date=datetime(2026, 11, 25, 12, 0, tzinfo=dt_timezone.utc),
        )

        warn_res = self.client.get(f"{detail_url}?tz=UTC")
        self.assertEqual(warn_res.status_code, status.HTTP_200_OK)
        self.assertEqual(warn_res.data["spent_amount"], "800.0000")
        self.assertEqual(warn_res.data["remaining_amount"], "200.0000")
        self.assertEqual(warn_res.data["percentage_used"], "80.00")
        self.assertEqual(warn_res.data["status"], "WARNING")

        # +300 -> 1100 spent -> 110.00% -> EXCEEDED, remaining = -100.0000
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.exp_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("300.0000"),
            transaction_date=datetime(2026, 12, 15, 12, 0, tzinfo=dt_timezone.utc),
        )
        exc_res = self.client.get(f"{detail_url}?tz=UTC")
        self.assertEqual(exc_res.data["spent_amount"], "1100.0000")
        self.assertEqual(exc_res.data["remaining_amount"], "-100.0000")
        self.assertEqual(exc_res.data["percentage_used"], "110.00")
        self.assertEqual(exc_res.data["status"], "EXCEEDED")

        # Soft-deactivate
        del_res = self.client.delete(detail_url)
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(del_res.data["is_active"])

        # User 2 cannot access User 1's budget
        self.client.force_authenticate(user=self.user2)
        self.assertEqual(
            self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND
        )
