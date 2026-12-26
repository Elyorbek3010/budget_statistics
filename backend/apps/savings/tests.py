"""Tests for SavingsGoal, SavingsGoalEntry, isolation, and wallet non-mutation."""

from datetime import date
from decimal import Decimal
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.transactions.services import calculate_currency_balance
from apps.users.models import User
from apps.wallets.services import add_currency_to_wallet, ensure_wallet_for_user


class SavingsGoalTests(APITestCase):
    """Comprehensive tests for savings goals and entry allocations."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="sav1@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        self.user2 = User.objects.create_user(
            email="sav2@example.com",
            password="StrongPassword123!",
            preferred_currency="USD",
        )
        self.w1 = ensure_wallet_for_user(self.user1)
        self.wc1_usd = self.w1.currencies.get(currency="USD")
        add_currency_to_wallet(
            self.w1, "EUR", opening_balance=Decimal("100.0000")
        )
        self.w2 = ensure_wallet_for_user(self.user2)
        self.wc2_usd = self.w2.currencies.get(currency="USD")
        self.list_create_url = reverse("savings:savings-goal-list-create")

    def test_goal_lifecycle_entries_and_wallet_isolation(self) -> None:
        self.client.force_authenticate(user=self.user1)

        # Create multiple goals in the same currency
        g1 = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_usd.id),
                "name": "Emergency Fund",
                "target_amount": "1000.0000",
                "target_date": "2027-06-01",
            },
            format="json",
        )
        self.assertEqual(g1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(g1.data["status"], "ACTIVE")
        goal_id = g1.data["id"]

        g2 = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc1_usd.id),
                "name": "Laptop",
                "target_amount": "2000.0000",
            },
            format="json",
        )
        self.assertEqual(g2.status_code, status.HTTP_201_CREATED)

        # Cannot create goal using another user's wallet_currency
        bad_wc = self.client.post(
            self.list_create_url,
            {
                "wallet_currency": str(self.wc2_usd.id),
                "name": "Hijack",
                "target_amount": "500.0000",
            },
            format="json",
        )
        self.assertEqual(bad_wc.status_code, status.HTTP_400_BAD_REQUEST)

        entries_url = reverse(
            "savings:savings-goal-entry-list-create",
            kwargs={"goal_id": goal_id},
        )
        detail_url = reverse(
            "savings:savings-goal-detail",
            kwargs={"goal_id": goal_id},
        )

        # Contribution +600
        c1 = self.client.post(
            entries_url,
            {
                "entry_type": "CONTRIBUTION",
                "amount": "600.0000",
                "entry_date": "2026-12-20",
                "description": "Bonus allocation",
            },
            format="json",
        )
        self.assertEqual(c1.status_code, status.HTTP_201_CREATED)
        c1_id = c1.data["id"]

        # Withdrawal exceeding saved (700 > 600) rejected
        w_too_much = self.client.post(
            entries_url,
            {
                "entry_type": "WITHDRAWAL",
                "amount": "700.0000",
                "entry_date": "2026-12-21",
            },
            format="json",
        )
        self.assertEqual(w_too_much.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid withdrawal -200 -> saved = 400
        w1 = self.client.post(
            entries_url,
            {
                "entry_type": "WITHDRAWAL",
                "amount": "200.0000",
                "entry_date": "2026-12-21",
            },
            format="json",
        )
        self.assertEqual(w1.status_code, status.HTTP_201_CREATED)

        # Voiding contribution c1 (+600) would make balance -200 -> rejected!
        c1_detail_url = reverse(
            "savings:savings-goal-entry-detail",
            kwargs={"goal_id": goal_id, "entry_id": c1_id},
        )
        self.assertEqual(
            self.client.delete(c1_detail_url).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Void withdrawal w1 first, then voiding c1 succeeds
        w1_detail_url = reverse(
            "savings:savings-goal-entry-detail",
            kwargs={"goal_id": goal_id, "entry_id": w1.data["id"]},
        )
        self.assertEqual(
            self.client.delete(w1_detail_url).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.delete(c1_detail_url).status_code,
            status.HTTP_200_OK,
        )

        # Contribute 1000 -> COMPLETED
        self.client.post(
            entries_url,
            {
                "entry_type": "CONTRIBUTION",
                "amount": "1000.0000",
                "entry_date": str(date(2026, 12, 22)),
            },
            format="json",
        )
        goal_res = self.client.get(detail_url)
        self.assertEqual(goal_res.data["saved_amount"], "1000.0000")
        self.assertEqual(goal_res.data["progress_percentage"], "100.00")
        self.assertEqual(goal_res.data["status"], "COMPLETED")

        # Wallet balance and transaction analytics must remain untouched (0.0000)
        self.assertEqual(
            calculate_currency_balance(self.wc1_usd), Decimal("0.0000")
        )
        an_res = self.client.get(
            f"{reverse('analytics:analytics-overview')}?currency=USD"
        )
        self.assertEqual(an_res.data["total_income"], "0.0000")
        self.assertEqual(an_res.data["total_expenses"], "0.0000")

        # Archive goal -> ARCHIVED, new entries rejected
        arch_res = self.client.delete(detail_url)
        self.assertEqual(arch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(arch_res.data["status"], "ARCHIVED")

        entry_after_archive = self.client.post(
            entries_url,
            {
                "entry_type": "CONTRIBUTION",
                "amount": "50.0000",
                "entry_date": "2026-12-23",
            },
            format="json",
        )
        self.assertEqual(
            entry_after_archive.status_code, status.HTTP_400_BAD_REQUEST
        )

        # User 2 cannot access User 1's goal
        self.client.force_authenticate(user=self.user2)
        self.assertEqual(
            self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND
        )
