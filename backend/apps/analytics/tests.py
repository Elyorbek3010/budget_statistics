"""Tests for financial analytics endpoints, aggregations, and timezone rules."""

from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction, void_transaction
from apps.users.models import User
from apps.wallets.services import add_currency_to_wallet, ensure_wallet_for_user


class AnalyticsAPITests(APITestCase):
    """Comprehensive tests for overview, trends, categories, and comparison APIs."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="an1@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        self.user2 = User.objects.create_user(
            email="an2@example.com",
            password="StrongPassword123!",
            preferred_currency="UZS",
        )
        self.w1 = ensure_wallet_for_user(self.user1)
        self.wc1_uzs = self.w1.currencies.get(currency="UZS")
        self.wc1_usd = add_currency_to_wallet(self.w1, "USD")

        self.w2 = ensure_wallet_for_user(self.user2)
        self.wc2_uzs = self.w2.currencies.get(currency="UZS")

        self.cat_salary = Category.objects.get(system_key="income_salary")
        self.cat_food = Category.objects.get(system_key="expense_food")
        self.cat_transport = Category.objects.get(system_key="expense_transport")
        self.cat_custom = Category.objects.create(
            user=self.user1,
            name="Special Health",
            category_type=Category.CategoryType.EXPENSE,
            icon="heart-pulse",
            color="#EF4444",
        )

        self.overview_url = reverse("analytics:analytics-overview")
        self.trends_url = reverse("analytics:analytics-trends")
        self.categories_url = reverse("analytics:analytics-categories")
        self.comparison_url = reverse("analytics:analytics-comparison")

    def test_overview_unauthenticated_and_zero_income_savings_rate(self) -> None:
        self.assertEqual(
            self.client.get(self.overview_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.user1)
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("50000.0000"),
            transaction_date=datetime(2026, 12, 10, 12, 0, tzinfo=dt_timezone.utc),
        )
        res = self.client.get(
            f"{self.overview_url}?currency=UZS&date_from=2026-12-01&date_to=2026-12-31"
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_income"], "0.0000")
        self.assertEqual(res.data["total_expenses"], "50000.0000")
        self.assertEqual(res.data["net_cash_flow"], "-50000.0000")
        self.assertEqual(res.data["savings_rate"], "0.00")

    def test_overview_isolation_currency_separation_and_void_exclusion(
        self,
    ) -> None:
        dt = datetime(2026, 12, 15, 10, 0, tzinfo=dt_timezone.utc)
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_salary,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("1000000.0000"),
            transaction_date=dt,
        )
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("250000.0000"),
            transaction_date=dt,
        )
        voided_tx = create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("900000.0000"),
            transaction_date=dt,
        )
        void_transaction(tx=voided_tx, user=self.user1)

        # Different currency for user1 must not mix into UZS
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_usd.id,
            category=self.cat_salary,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("500.0000"),
            transaction_date=dt,
        )
        # Other user's UZS must not leak
        create_transaction(
            user=self.user2,
            wallet_currency_id=self.wc2_uzs.id,
            category=self.cat_salary,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("9999999.0000"),
            transaction_date=dt,
        )

        self.client.force_authenticate(user=self.user1)
        res = self.client.get(
            f"{self.overview_url}?currency=UZS&date_from=2026-12-01&date_to=2026-12-31"
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["currency"], "UZS")
        self.assertEqual(res.data["total_income"], "1000000.0000")
        self.assertEqual(res.data["total_expenses"], "250000.0000")
        self.assertEqual(res.data["net_cash_flow"], "750000.0000")
        self.assertEqual(res.data["savings_rate"], "75.00")
        self.assertEqual(res.data["transaction_count"], 2)

    def test_trends_daily_weekly_monthly_and_timezone_boundaries(self) -> None:
        # 2026-12-01 21:00 UTC is 2026-12-02 02:00 in Asia/Tashkent (+05:00)
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_salary,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("300000.0000"),
            transaction_date=datetime(2026, 12, 1, 21, 0, tzinfo=dt_timezone.utc),
        )
        self.client.force_authenticate(user=self.user1)

        daily_tz = self.client.get(
            f"{self.trends_url}?currency=UZS&interval=daily&date_from=2026-12-01&date_to=2026-12-03&tz=Asia/Tashkent"
        )
        self.assertEqual(daily_tz.status_code, status.HTTP_200_OK)
        points = {p["period_label"]: p for p in daily_tz.data["points"]}
        self.assertEqual(len(points), 3)
        self.assertEqual(points["2026-12-01"]["income"], "0.0000")
        self.assertEqual(points["2026-12-02"]["income"], "300000.0000")
        self.assertEqual(points["2026-12-03"]["income"], "0.0000")

        weekly = self.client.get(
            f"{self.trends_url}?currency=UZS&interval=weekly&date_from=2026-12-01&date_to=2026-12-14&tz=UTC"
        )
        self.assertEqual(weekly.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(weekly.data["points"]), 2)

        monthly = self.client.get(
            f"{self.trends_url}?currency=UZS&interval=monthly&date_from=2026-11-01&date_to=2026-12-31&tz=UTC"
        )
        self.assertEqual(monthly.status_code, status.HTTP_200_OK)
        self.assertEqual(len(monthly.data["points"]), 2)
        self.assertEqual(monthly.data["points"][1]["period_label"], "2026-12")

        bad_dates = self.client.get(
            f"{self.trends_url}?currency=UZS&date_from=2026-12-10&date_to=2026-12-01"
        )
        self.assertEqual(bad_dates.status_code, status.HTTP_400_BAD_REQUEST)

    def test_category_analytics_preserves_inactive_categories(self) -> None:
        dt = datetime(2026, 12, 10, 12, 0, tzinfo=dt_timezone.utc)
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("300.0000"),
            transaction_date=dt,
        )
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_custom,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("100.0000"),
            transaction_date=dt,
        )
        # Deactivate custom category; historical analytics must still include it
        self.cat_custom.is_active = False
        self.cat_custom.save(update_fields=["is_active", "updated_at"])

        self.client.force_authenticate(user=self.user1)
        res = self.client.get(
            f"{self.categories_url}?currency=UZS&category_type=EXPENSE&date_from=2026-12-01&date_to=2026-12-31"
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["total_amount"], "400.0000")
        self.assertEqual(len(res.data["categories"]), 2)
        self.assertEqual(res.data["categories"][0]["percentage"], "75.00")
        self.assertEqual(res.data["categories"][1]["category_name"], "Special Health")
        self.assertEqual(res.data["categories"][1]["percentage"], "25.00")

    def test_period_comparison_and_zero_previous_handling(self) -> None:
        # Current period: Dec 11 - Dec 20 (10 days); previous: Dec 1 - Dec 10
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("200.0000"),
            transaction_date=datetime(2026, 12, 5, 12, 0, tzinfo=dt_timezone.utc),
        )
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_food,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("300.0000"),
            transaction_date=datetime(2026, 12, 15, 12, 0, tzinfo=dt_timezone.utc),
        )
        create_transaction(
            user=self.user1,
            wallet_currency_id=self.wc1_uzs.id,
            category=self.cat_salary,
            transaction_type=Transaction.TransactionType.INCOME,
            income_classification=Transaction.IncomeClassification.FIXED,
            amount=Decimal("1000.0000"),
            transaction_date=datetime(2026, 12, 15, 12, 0, tzinfo=dt_timezone.utc),
        )

        self.client.force_authenticate(user=self.user1)
        res = self.client.get(
            f"{self.comparison_url}?currency=UZS&date_from=2026-12-11&date_to=2026-12-20"
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["current_expenses"], "300.0000")
        self.assertEqual(res.data["previous_expenses"], "200.0000")
        self.assertEqual(res.data["expense_percentage_change"], "50.00")
        self.assertEqual(res.data["current_income"], "1000.0000")
        self.assertEqual(res.data["previous_income"], "0.0000")
        self.assertIsNone(res.data["income_percentage_change"])
