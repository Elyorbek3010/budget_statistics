"""Tests for Transaction models, validation, ledger balances, opening-balance lock, and API."""

import uuid
from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction as db_transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.test import APITestCase
from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.transactions.services import (
    calculate_currency_balance,
    create_transaction,
    update_transaction,
    void_transaction,
)
from apps.users.models import User
from apps.wallets.services import (
    add_currency_to_wallet,
    ensure_wallet_for_user,
    update_wallet_currency,
)


class TransactionModelAndServiceTests(TestCase):
    """Tests for Transaction model constraints, validation, and balance aggregation."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="txuser1@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        self.user2 = User.objects.create_user(
            email="txuser2@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        self.wallet1 = ensure_wallet_for_user(self.user1)
        self.wc_uzs = self.wallet1.currencies.get(currency="UZS")
        self.wc_usd = add_currency_to_wallet(
            self.wallet1, "USD", opening_balance=Decimal("100.0000")
        )
        self.wallet2 = ensure_wallet_for_user(self.user2)
        self.wc_user2 = self.wallet2.currencies.get(currency="USD")

        self.income_cat = Category.objects.get(system_key="income_salary")
        self.expense_cat = Category.objects.get(system_key="expense_food")
        self.user2_custom_cat = Category.objects.create(
            user=self.user2,
            name="User2 Custom",
            category_type=Category.CategoryType.EXPENSE,
        )
        self.inactive_cat = Category.objects.create(
            user=self.user1,
            name="Archived Expense",
            category_type=Category.CategoryType.EXPENSE,
            is_active=False,
        )

    def test_income_and_expense_creation_uuid_and_decimal_precision(self) -> None:
        now = timezone.now()
        income_tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_uzs.id,
            category=self.income_cat,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("5000000.1234"),
            description="Monthly salary",
            transaction_date=now,
        )
        expense_tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_uzs.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            income_classification=None,
            amount=Decimal("125000.5000"),
            description="Groceries",
            transaction_date=now,
        )
        self.assertIsInstance(income_tx.id, uuid.UUID)
        self.assertEqual(income_tx.amount, Decimal("5000000.1234"))
        self.assertEqual(income_tx.currency, "UZS")
        self.assertIsNone(expense_tx.income_classification)

    def test_negative_zero_and_classification_constraints(self) -> None:
        now = timezone.now()
        bad_zero = Transaction(
            user=self.user1,
            wallet_currency=self.wc_uzs,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("0.0000"),
            transaction_date=now,
        )
        with self.assertRaises(DjangoValidationError):
            bad_zero.full_clean()

        with self.assertRaises(IntegrityError):
            with db_transaction.atomic():
                Transaction.objects.create(
                    user=self.user1,
                    wallet_currency=self.wc_uzs,
                    category=self.expense_cat,
                    transaction_type=Transaction.TransactionType.EXPENSE,
                    amount=Decimal("-50.0000"),
                    transaction_date=now,
                )

        with self.assertRaises(DRFValidationError):
            create_transaction(
                user=self.user1,
                wallet_currency_id=self.wc_uzs.id,
                category=self.expense_cat,
                transaction_type=Transaction.TransactionType.EXPENSE,
                income_classification=Transaction.IncomeClassification.FIXED,
                amount=Decimal("10.0000"),
                transaction_date=now,
            )

        with self.assertRaises(DRFValidationError):
            create_transaction(
                user=self.user1,
                wallet_currency_id=self.wc_uzs.id,
                category=self.income_cat,
                transaction_type=Transaction.TransactionType.INCOME,
                income_classification=None,
                amount=Decimal("10.0000"),
                transaction_date=now,
            )

    def test_ownership_category_type_and_inactive_validation(self) -> None:
        now = timezone.now()
        # Other user's wallet_currency rejected
        with self.assertRaises(DRFValidationError):
            create_transaction(
                user=self.user1,
                wallet_currency_id=self.wc_user2.id,
                category=self.expense_cat,
                transaction_type=Transaction.TransactionType.EXPENSE,
                amount=Decimal("10.0000"),
                transaction_date=now,
            )

        # Other user's custom category rejected
        with self.assertRaises(DRFValidationError):
            create_transaction(
                user=self.user1,
                wallet_currency_id=self.wc_uzs.id,
                category=self.user2_custom_cat,
                transaction_type=Transaction.TransactionType.EXPENSE,
                amount=Decimal("10.0000"),
                transaction_date=now,
            )

        # Inactive category rejected
        with self.assertRaises(DRFValidationError):
            create_transaction(
                user=self.user1,
                wallet_currency_id=self.wc_uzs.id,
                category=self.inactive_cat,
                transaction_type=Transaction.TransactionType.EXPENSE,
                amount=Decimal("10.0000"),
                transaction_date=now,
            )

        # Mismatched category type rejected
        with self.assertRaises(DRFValidationError):
            create_transaction(
                user=self.user1,
                wallet_currency_id=self.wc_uzs.id,
                category=self.expense_cat,
                transaction_type=Transaction.TransactionType.INCOME,
                income_classification=Transaction.IncomeClassification.VARIABLE,
                amount=Decimal("10.0000"),
                transaction_date=now,
            )

    def test_balance_calculation_currency_isolation_and_void_exclusion(self) -> None:
        now = timezone.now()
        self.assertEqual(calculate_currency_balance(self.wc_usd), Decimal("100.0000"))

        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_usd.id,
            category=self.income_cat,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("250.0000"),
            transaction_date=now,
        )
        exp_tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_usd.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("40.0000"),
            transaction_date=now,
        )
        voided_tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_usd.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("999.0000"),
            transaction_date=now,
        )
        # UZS transaction must not affect USD balance
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_uzs.id,
            category=self.income_cat,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.OTHER,
            amount=Decimal("500000.0000"),
            transaction_date=now,
        )

        void_transaction(tx=voided_tx, user=self.user1)

        # 100 + 250 - 40 = 310.0000 (voided 999 excluded)
        self.assertEqual(calculate_currency_balance(self.wc_usd), Decimal("310.0000"))
        self.assertEqual(
            calculate_currency_balance(self.wc_uzs), Decimal("500000.0000")
        )

        # Voided transaction cannot be modified
        with self.assertRaises(DRFValidationError):
            update_transaction(
                tx=voided_tx,
                user=self.user1,
                amount=Decimal("10.0000"),
            )

        # Updating non-voided transaction updates balance
        update_transaction(
            tx=exp_tx,
            user=self.user1,
            amount=Decimal("60.0000"),
        )
        self.assertEqual(calculate_currency_balance(self.wc_usd), Decimal("290.0000"))

    def test_opening_balance_immutable_after_first_transaction_even_if_voided(
        self,
    ) -> None:
        # Allowed before first transaction
        updated = update_wallet_currency(
            self.wc_uzs, opening_balance=Decimal("1000000.0000")
        )
        self.assertEqual(updated.opening_balance, Decimal("1000000.0000"))

        tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc_uzs.id,
            category=self.income_cat,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("500000.0000"),
            transaction_date=timezone.now(),
        )

        # Immutable after first transaction
        with self.assertRaises(DRFValidationError):
            update_wallet_currency(
                self.wc_uzs, opening_balance=Decimal("2000000.0000")
            )

        # Remains immutable even after voiding
        void_transaction(tx=tx, user=self.user1)
        with self.assertRaises(DRFValidationError):
            update_wallet_currency(
                self.wc_uzs, opening_balance=Decimal("2000000.0000")
            )


class TransactionAPITests(APITestCase):
    """Tests for Transaction REST API, filtering, pagination, and Wallet balance."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="txapi1@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        self.user2 = User.objects.create_user(
            email="txapi2@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        self.wallet1 = ensure_wallet_for_user(self.user1)
        self.wc1_uzs = self.wallet1.currencies.get(currency="UZS")
        self.wc1_usd = add_currency_to_wallet(
            self.wallet1, "USD", opening_balance=Decimal("50.0000")
        )
        self.income_cat = Category.objects.get(system_key="income_salary")
        self.expense_cat = Category.objects.get(system_key="expense_food")
        self.list_create_url = reverse("transactions:transaction-list-create")
        self.wallet_url = reverse("wallets:wallet-detail")

    def test_unauthenticated_rejected(self) -> None:
        self.assertEqual(
            self.client.get(self.list_create_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post(self.list_create_url, {}).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_crud_soft_delete_isolation_and_wallet_balance_integration(self) -> None:
        self.client.force_authenticate(user=self.user1)
        now = timezone.now()

        # Create INCOME
        inc_res = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.income_cat.id),
                "transaction_type": "INCOME",
                "income_classification": "FIXED",
                "amount": "5000000.0000",
                "description": "January salary",
                "transaction_date": now.isoformat(),
            },
            format="json",
        )
        self.assertEqual(inc_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(inc_res.data["currency"], "UZS")

        # Create EXPENSE
        exp_res = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_uzs.id),
                "category": str(self.expense_cat.id),
                "transaction_type": "EXPENSE",
                "amount": "200000.0000",
                "description": "Supermarket",
                "transaction_date": (now + timedelta(minutes=5)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(exp_res.status_code, status.HTTP_201_CREATED)
        exp_id = exp_res.data["id"]

        # Verify GET /api/v1/wallet/ includes calculated current_balance
        wallet_res = self.client.get(self.wallet_url)
        self.assertEqual(wallet_res.status_code, status.HTTP_200_OK)
        balances = {
            item["currency"]: item["current_balance"]
            for item in wallet_res.data["currencies"]
        }
        editable_map = {
            item["currency"]: item["opening_balance_editable"]
            for item in wallet_res.data["currencies"]
        }
        self.assertEqual(balances["UZS"], "4800000.0000")
        self.assertEqual(balances["USD"], "50.0000")
        self.assertFalse(editable_map["UZS"])
        self.assertTrue(editable_map["USD"])

        # PATCH opening_balance rejected once transactions exist
        wc_detail_url = reverse(
            "wallets:wallet-currency-detail",
            kwargs={"currency_id": str(self.wc1_uzs.id)},
        )
        self.assertEqual(
            self.client.patch(
                wc_detail_url,
                {"opening_balance": "100.0000"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # User 2 cannot access User 1's transaction
        self.client.force_authenticate(user=self.user2)
        exp_detail_url = reverse(
            "transactions:transaction-detail",
            kwargs={"transaction_id": exp_id},
        )
        self.assertEqual(
            self.client.get(exp_detail_url).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                exp_detail_url, {"amount": "1.0000"}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # User 1 updates and then soft-deletes (voids) expense
        self.client.force_authenticate(user=self.user1)
        patch_res = self.client.patch(
            exp_detail_url,
            {"amount": "300000.0000"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["amount"], "300000.0000")

        del_res = self.client.delete(exp_detail_url)
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertTrue(del_res.data["is_voided"])
        self.assertIsNotNone(del_res.data["voided_at"])

        # Cannot edit voided transaction
        self.assertEqual(
            self.client.patch(
                exp_detail_url, {"amount": "100.0000"}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_filtering_search_ordering_and_pagination(self) -> None:
        now = timezone.now()
        custom_cat = Category.objects.create(
            user=self.user1,
            name="Freelance Design",
            category_type=Category.CategoryType.INCOME,
        )
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_usd.id,
            category=custom_cat,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.VARIABLE,
            amount=Decimal("400.0000"),
            description="Logo project",
            transaction_date=now - timedelta(days=2),
        )
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("50000.0000"),
            description="Coffee beans",
            transaction_date=now - timedelta(days=1),
        )
        # Deactivating custom_cat must preserve existing transaction reference
        custom_cat.is_active = False
        custom_cat.save(update_fields=["is_active", "updated_at"])

        self.client.force_authenticate(user=self.user1)

        list_res = self.client.get(self.list_create_url)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data["count"], 2)
        # Newest first
        self.assertEqual(list_res.data["results"][0]["description"], "Coffee beans")

        usd_res = self.client.get(f"{self.list_create_url}?currency=USD")
        self.assertEqual(usd_res.status_code, status.HTTP_200_OK)
        self.assertEqual(usd_res.data["count"], 1)
        self.assertEqual(
            usd_res.data["results"][0]["category_name"], "Freelance Design"
        )

        search_res = self.client.get(f"{self.list_create_url}?search=Logo")
        self.assertEqual(search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(search_res.data["count"], 1)

        bad_range = self.client.get(
            f"{self.list_create_url}?date_from={(now).isoformat()}&date_to={(now - timedelta(days=3)).isoformat()}"
        )
        self.assertEqual(bad_range.status_code, status.HTTP_400_BAD_REQUEST)
