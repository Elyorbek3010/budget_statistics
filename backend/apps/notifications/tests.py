"""Comprehensive tests for in-app notifications and financial alert integrations."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.budgets.services import create_budget
from apps.categories.models import Category
from apps.recurring.services import (
    create_recurring_rule,
    execute_recurring_occurrence,
)
from apps.savings.models import SavingsGoalEntry
from apps.savings.services import create_goal_entry, create_savings_goal
from apps.transactions.models import Transaction
from apps.transactions.services import create_transaction
from apps.wallets.services import ensure_wallet_for_user

from .models import Notification
from .services import (
    create_notification,
    get_unread_notification_count,
)

User = get_user_model()


class NotificationDomainAndIntegrationTests(APITestCase):
    """Test notification model constraints and event integrations."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="notif@example.com",
            password="StrongPassword123!",
            first_name="Ali",
            last_name="Valiyev",
            preferred_currency="USD",
        )
        self.other_user = User.objects.create_user(
            email="notif-other@example.com",
            password="StrongPassword123!",
            first_name="Other",
            last_name="User",
            preferred_currency="USD",
        )
        self.wallet = ensure_wallet_for_user(self.user)
        self.usd_wc = self.wallet.currencies.get(currency="USD")
        self.income_cat = Category.objects.filter(
            category_type=Category.CategoryType.INCOME, user__isnull=True
        ).first()
        self.expense_cat = Category.objects.filter(
            category_type=Category.CategoryType.EXPENSE, user__isnull=True
        ).first()

    def test_create_notification_idempotency_and_action_url_validation(self):
        notif, created = create_notification(
            user=self.user,
            notification_type=Notification.NotificationType.BUDGET_WARNING,
            title_key="notifications.events.budgetWarning.title",
            message_key="notifications.events.budgetWarning.message",
            event_key="test:unique:1",
            payload={"currency": "USD", "budget_percentage": "80.00"},
            action_url="/budgets",
        )
        self.assertTrue(created)
        self.assertIsNotNone(notif.id)

        dup, dup_created = create_notification(
            user=self.user,
            notification_type=Notification.NotificationType.BUDGET_WARNING,
            title_key="notifications.events.budgetWarning.title",
            message_key="notifications.events.budgetWarning.message",
            event_key="test:unique:1",
            action_url="/budgets",
        )
        self.assertFalse(dup_created)
        self.assertEqual(notif.id, dup.id)

        with self.assertRaises(ValidationError):
            create_notification(
                user=self.user,
                notification_type=Notification.NotificationType.BUDGET_WARNING,
                title_key="t",
                message_key="m",
                event_key="test:bad-url",
                action_url="https://evil.example.com",
            )

        with self.assertRaises(ValidationError):
            create_notification(
                user=self.user,
                notification_type=Notification.NotificationType.BUDGET_WARNING,
                title_key="t",
                message_key="m",
                event_key="test:bad-url-2",
                action_url="//evil.example.com",
            )

    def test_read_and_dismiss_timestamp_check_constraints(self):
        with self.assertRaises(IntegrityError):
            Notification.objects.create(
                user=self.user,
                notification_type=Notification.NotificationType.BUDGET_WARNING,
                title_key="t",
                message_key="m",
                event_key="test:bad-read",
                is_read=True,
                read_at=None,
            )

    def test_budget_80_100_exceeded_alerts_are_idempotent(self):
        create_budget(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.expense_cat,
            amount=Decimal("100.0000"),
            month="2026-05",
        )

        # 80% -> BUDGET_WARNING
        create_transaction(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("80.0000"),
            transaction_date=datetime(2026, 5, 5, 12, 0, tzinfo=timezone.utc),
        )
        types = list(
            Notification.objects.filter(user=self.user).values_list(
                "notification_type", flat=True
            )
        )
        self.assertEqual(types, [Notification.NotificationType.BUDGET_WARNING])

        # +20 = 100% -> BUDGET_REACHED (no duplicate WARNING)
        create_transaction(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("20.0000"),
            transaction_date=datetime(2026, 5, 6, 12, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.BUDGET_WARNING,
            ).count(),
            1,
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.BUDGET_REACHED,
            ).count(),
            1,
        )

        # +10 = 110% -> BUDGET_EXCEEDED
        create_transaction(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("10.0000"),
            transaction_date=datetime(2026, 5, 7, 12, 0, tzinfo=timezone.utc),
        )
        # Another expense while still exceeded does not duplicate BUDGET_EXCEEDED
        create_transaction(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.expense_cat,
            transaction_type=Transaction.TransactionType.EXPENSE,
            amount=Decimal("15.0000"),
            transaction_date=datetime(2026, 5, 8, 12, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.BUDGET_EXCEEDED,
            ).count(),
            1,
        )

    def test_recurring_success_and_failure_notifications(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.income_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("2000.0000"),
            description="Salary",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 5, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        scheduled_at = rule.next_run_at

        # Transient error should NOT emit failure notification
        with patch(
            "apps.recurring.services.create_transaction",
            side_effect=RuntimeError("Transient blip"),
        ):
            execute_recurring_occurrence(
                rule.id, now=datetime(2026, 5, 1, 9, 5, tzinfo=timezone.utc)
            )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.RECURRING_FAILURE,
            ).count(),
            0,
        )

        # Successful retry emits exactly ONE success notification
        execute_recurring_occurrence(
            rule.id, now=datetime(2026, 5, 1, 9, 10, tzinfo=timezone.utc)
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.RECURRING_SUCCESS,
            ).count(),
            1,
        )

        # Redelivery does NOT duplicate RECURRING_SUCCESS
        type(rule).objects.filter(pk=rule.pk).update(next_run_at=scheduled_at)
        execute_recurring_occurrence(
            rule.id, now=datetime(2026, 5, 1, 9, 15, tzinfo=timezone.utc)
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.RECURRING_SUCCESS,
            ).count(),
            1,
        )

        # Inactive category (actionable failure) DOES emit RECURRING_FAILURE
        custom_cat = Category.objects.create(
            user=self.user,
            name="Temp Sub",
            category_type=Category.CategoryType.EXPENSE,
            icon="tag",
            color="#112233",
        )
        fail_rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=custom_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("20.0000"),
            description="Sub",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 5, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        custom_cat.is_active = False
        custom_cat.save(update_fields=["is_active"])
        execute_recurring_occurrence(
            fail_rule.id, now=datetime(2026, 5, 1, 9, 5, tzinfo=timezone.utc)
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.RECURRING_FAILURE,
            ).count(),
            1,
        )

    def test_savings_milestones_25_50_75_100_are_idempotent(self):
        goal = create_savings_goal(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            name="Laptop",
            target_amount=Decimal("1000.0000"),
        )
        create_goal_entry(
            goal=goal,
            user=self.user,
            entry_type=SavingsGoalEntry.EntryType.CONTRIBUTION,
            amount=Decimal("500.0000"),
            entry_date=date(2026, 5, 1),
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.SAVINGS_MILESTONE,
            ).count(),
            2,  # 25% and 50%
        )

        # Withdraw and re-contribute past 50% -> NO duplicate 25%/50% alerts
        create_goal_entry(
            goal=goal,
            user=self.user,
            entry_type=SavingsGoalEntry.EntryType.WITHDRAWAL,
            amount=Decimal("300.0000"),
            entry_date=date(2026, 5, 2),
        )
        create_goal_entry(
            goal=goal,
            user=self.user,
            entry_type=SavingsGoalEntry.EntryType.CONTRIBUTION,
            amount=Decimal("800.0000"),
            entry_date=date(2026, 5, 3),
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.SAVINGS_MILESTONE,
            ).count(),
            3,  # 25%, 50%, 75%
        )
        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type=Notification.NotificationType.SAVINGS_COMPLETED,
            ).count(),
            1,
        )


class NotificationAPITests(APITestCase):
    """Test notification REST API endpoints, idempotency, and user isolation."""

    def setUp(self):
        self.user_a = User.objects.create_user(
            email="na@example.com",
            password="StrongPassword123!",
            first_name="A",
            last_name="User",
            preferred_currency="USD",
        )
        self.user_b = User.objects.create_user(
            email="nb@example.com",
            password="StrongPassword123!",
            first_name="B",
            last_name="User",
            preferred_currency="USD",
        )
        self.n1, _ = create_notification(
            user=self.user_a,
            notification_type=Notification.NotificationType.BUDGET_WARNING,
            title_key="notifications.events.budgetWarning.title",
            message_key="notifications.events.budgetWarning.message",
            event_key="a:1",
            action_url="/budgets",
        )
        self.n2, _ = create_notification(
            user=self.user_a,
            notification_type=Notification.NotificationType.SAVINGS_COMPLETED,
            title_key="notifications.events.savingsCompleted.title",
            message_key="notifications.events.savingsCompleted.message",
            event_key="a:2",
            action_url="/savings-goals",
        )

    def test_unauthenticated_rejected(self):
        self.assertEqual(
            self.client.get(reverse("notifications:notification-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(
                reverse("notifications:notification-unread-count")
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_list_unread_count_read_dismiss_and_isolation(self):
        self.client.force_authenticate(user=self.user_a)

        count_res = self.client.get(
            reverse("notifications:notification-unread-count")
        )
        self.assertEqual(count_res.status_code, status.HTTP_200_OK)
        self.assertEqual(count_res.data["unread_count"], 2)

        # Mark one as read (idempotent)
        read_url = reverse(
            "notifications:notification-mark-read",
            kwargs={"notification_id": self.n1.id},
        )
        r1 = self.client.post(read_url)
        r2 = self.client.post(read_url)
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertTrue(r1.data["is_read"])
        self.assertIsNotNone(r1.data["read_at"])
        self.assertEqual(get_unread_notification_count(self.user_a), 1)

        # Filter unread
        unread_list = self.client.get(
            reverse("notifications:notification-list"), {"is_read": "false"}
        )
        self.assertEqual(unread_list.data["count"], 1)

        # Mark all read
        all_read = self.client.post(
            reverse("notifications:notification-read-all")
        )
        self.assertEqual(all_read.status_code, status.HTTP_200_OK)
        self.assertEqual(all_read.data["updated_count"], 1)
        self.assertEqual(get_unread_notification_count(self.user_a), 0)

        # Dismiss n2 (idempotent, hidden by default, visible with include_dismissed=true)
        dismiss_url = reverse(
            "notifications:notification-dismiss",
            kwargs={"notification_id": self.n2.id},
        )
        d1 = self.client.post(dismiss_url)
        d2 = self.client.post(dismiss_url)
        self.assertEqual(d1.status_code, status.HTTP_200_OK)
        self.assertEqual(d2.status_code, status.HTTP_200_OK)
        self.assertTrue(d1.data["is_dismissed"])
        self.assertIsNotNone(d1.data["dismissed_at"])

        default_list = self.client.get(reverse("notifications:notification-list"))
        self.assertEqual(default_list.data["count"], 1)

        incl_list = self.client.get(
            reverse("notifications:notification-list"),
            {"include_dismissed": "true"},
        )
        self.assertEqual(incl_list.data["count"], 2)

        # User B cannot access User A's notification
        self.client.force_authenticate(user=self.user_b)
        self.assertEqual(
            self.client.post(read_url).status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(
            self.client.post(dismiss_url).status_code, status.HTTP_404_NOT_FOUND
        )
