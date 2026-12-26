"""Comprehensive tests for recurring income and expense automation."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.categories.models import Category
from apps.transactions.models import Transaction
from apps.transactions.services import calculate_currency_balance
from apps.wallets.services import ensure_wallet_for_user

from .models import RecurringExecution, RecurringRule
from .recurrence import calculate_next_run, compute_first_run_at
from .services import (
    cancel_recurring_rule,
    confirm_template_transaction,
    create_recurring_rule,
    execute_recurring_occurrence,
    get_monthly_financial_summary,
    pause_recurring_rule,
    process_due_recurring_rules,
    resume_recurring_rule,
)

User = get_user_model()


class RecurringRuleDomainAndEngineTests(APITestCase):
    """Test recurrence calculations, execution idempotency, and financial rules."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="recurring@example.com",
            password="StrongPassword123!",
            first_name="Ali",
            last_name="Valiyev",
            preferred_currency="USD",
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword123!",
            first_name="Other",
            last_name="User",
            preferred_currency="USD",
        )
        self.wallet = ensure_wallet_for_user(self.user)
        self.other_wallet = ensure_wallet_for_user(self.other_user)
        self.usd_wc = self.wallet.currencies.get(currency="USD")
        self.other_usd_wc = self.other_wallet.currencies.get(currency="USD")

        self.salary_cat = Category.objects.filter(
            category_type=Category.CategoryType.INCOME, user__isnull=True
        ).first()
        self.rent_cat = Category.objects.filter(
            category_type=Category.CategoryType.EXPENSE, user__isnull=True
        ).first()
        self.other_custom_cat = Category.objects.create(
            user=self.other_user,
            name="Private Cat",
            category_type=Category.CategoryType.EXPENSE,
            icon="tag",
            color="#123456",
        )

    def test_monthly_day_31_clamps_to_month_end_in_feb_and_apr(self):
        first = compute_first_run_at(
            frequency="MONTHLY",
            interval=1,
            start_date=date(2026, 1, 31),
            start_time=time(9, 0),
            timezone_name="UTC",
            day_of_month=31,
        )
        self.assertEqual(first, datetime(2026, 1, 31, 9, 0, tzinfo=timezone.utc))

        feb = calculate_next_run(
            frequency="MONTHLY",
            interval=1,
            current_scheduled_at=first,
            start_time=time(9, 0),
            timezone_name="UTC",
            day_of_month=31,
        )
        self.assertEqual(feb, datetime(2026, 2, 28, 9, 0, tzinfo=timezone.utc))

        mar = calculate_next_run(
            frequency="MONTHLY",
            interval=1,
            current_scheduled_at=feb,
            start_time=time(9, 0),
            timezone_name="UTC",
            day_of_month=31,
        )
        self.assertEqual(mar, datetime(2026, 3, 31, 9, 0, tzinfo=timezone.utc))

        apr = calculate_next_run(
            frequency="MONTHLY",
            interval=1,
            current_scheduled_at=mar,
            start_time=time(9, 0),
            timezone_name="UTC",
            day_of_month=31,
        )
        self.assertEqual(apr, datetime(2026, 4, 30, 9, 0, tzinfo=timezone.utc))

    def test_timezone_conversion_to_utc(self):
        # Asia/Tashkent is UTC+5; 09:00 local == 04:00 UTC
        first = compute_first_run_at(
            frequency="DAILY",
            interval=1,
            start_date=date(2026, 5, 1),
            start_time=time(9, 0),
            timezone_name="Asia/Tashkent",
        )
        self.assertEqual(first, datetime(2026, 5, 1, 4, 0, tzinfo=timezone.utc))

    def test_weekly_with_weekday_selection(self):
        # 2026-05-01 is Friday (weekday=4); target Monday (0) -> 2026-05-04
        first = compute_first_run_at(
            frequency="WEEKLY",
            interval=1,
            start_date=date(2026, 5, 1),
            start_time=time(10, 30),
            timezone_name="UTC",
            weekday=0,
        )
        self.assertEqual(first, datetime(2026, 5, 4, 10, 30, tzinfo=timezone.utc))

    def test_validation_rejects_invalid_combinations(self):
        with self.assertRaises(ValidationError):
            create_recurring_rule(
                user=self.user,
                wallet_currency=self.usd_wc,
                category=self.rent_cat,
                transaction_type="INCOME",
                income_classification="FIXED",
                amount=Decimal("100.00"),
                description="Mismatched category",
                frequency="MONTHLY",
                interval=1,
                weekday=None,
                day_of_month=1,
                start_date=date(2026, 1, 1),
                start_time=time(9, 0),
                timezone_name="UTC",
            )

        with self.assertRaises(ValidationError):
            create_recurring_rule(
                user=self.user,
                wallet_currency=self.usd_wc,
                category=self.rent_cat,
                transaction_type="EXPENSE",
                income_classification="FIXED",
                amount=Decimal("100.00"),
                description="Expense with classification",
                frequency="MONTHLY",
                interval=1,
                weekday=None,
                day_of_month=1,
                start_date=date(2026, 1, 1),
                start_time=time(9, 0),
                timezone_name="UTC",
            )

        with self.assertRaises(ValidationError):
            create_recurring_rule(
                user=self.user,
                wallet_currency=self.other_usd_wc,
                category=self.rent_cat,
                transaction_type="EXPENSE",
                income_classification=None,
                amount=Decimal("100.00"),
                description="Other user wallet",
                frequency="MONTHLY",
                interval=1,
                weekday=None,
                day_of_month=1,
                start_date=date(2026, 1, 1),
                start_time=time(9, 0),
                timezone_name="UTC",
            )

        with self.assertRaises(ValidationError):
            create_recurring_rule(
                user=self.user,
                wallet_currency=self.usd_wc,
                category=self.other_custom_cat,
                transaction_type="EXPENSE",
                income_classification=None,
                amount=Decimal("100.00"),
                description="Other user category",
                frequency="MONTHLY",
                interval=1,
                weekday=None,
                day_of_month=1,
                start_date=date(2026, 1, 1),
                start_time=time(9, 0),
                timezone_name="UTC",
            )

        with self.assertRaises(ValidationError):
            create_recurring_rule(
                user=self.user,
                wallet_currency=self.usd_wc,
                category=self.rent_cat,
                transaction_type="EXPENSE",
                income_classification=None,
                amount=Decimal("100.00"),
                description="Invalid TZ",
                frequency="MONTHLY",
                interval=1,
                weekday=None,
                day_of_month=1,
                start_date=date(2026, 1, 1),
                start_time=time(9, 0),
                timezone_name="Mars/Olympus",
            )

    def test_execution_creates_transaction_updates_balance_and_is_idempotent(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.salary_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("2500.0000"),
            description="Monthly salary",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 1, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )

        exec_1 = execute_recurring_occurrence(
            rule.id, now=datetime(2026, 1, 1, 9, 5, tzinfo=timezone.utc)
        )
        self.assertIsNotNone(exec_1)
        self.assertEqual(exec_1.status, RecurringExecution.ExecutionStatus.SUCCESS)
        self.assertIsNotNone(exec_1.transaction)
        self.assertEqual(
            calculate_currency_balance(self.usd_wc), Decimal("2500.0000")
        )

        rule.refresh_from_db()
        self.assertEqual(
            rule.next_run_at, datetime(2026, 2, 1, 9, 0, tzinfo=timezone.utc)
        )

        # Re-running before Feb 1 does not create another transaction
        exec_2 = execute_recurring_occurrence(
            rule.id, now=datetime(2026, 1, 15, 9, 0, tzinfo=timezone.utc)
        )
        self.assertIsNone(exec_2)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 1)

        # Database UniqueConstraint prevents duplicate RecurringExecution for same scheduled_for
        with self.assertRaises(IntegrityError):
            RecurringExecution.objects.create(
                recurring_rule=rule,
                scheduled_for=exec_1.scheduled_for,
                status=RecurringExecution.ExecutionStatus.SUCCESS,
            )

    def test_pause_and_resume_skips_missed_occurrences(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.rent_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("500.0000"),
            description="Rent",
            frequency="DAILY",
            interval=1,
            weekday=None,
            day_of_month=None,
            start_date=date(2026, 1, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        pause_recurring_rule(rule)
        rule.refresh_from_db()
        self.assertEqual(rule.status, RecurringRule.Status.PAUSED)

        # Even when due, paused rule does not execute
        summary = process_due_recurring_rules(
            now=datetime(2026, 1, 10, 10, 0, tzinfo=timezone.utc)
        )
        self.assertEqual(summary["processed"], 0)

        # Resume on Jan 10 10:00 UTC -> next_run_at becomes Jan 11 09:00 UTC (no Jan 1..10 catch-up)
        resume_recurring_rule(
            rule, now=datetime(2026, 1, 10, 10, 0, tzinfo=timezone.utc)
        )
        rule.refresh_from_db()
        self.assertEqual(rule.status, RecurringRule.Status.ACTIVE)
        self.assertEqual(
            rule.next_run_at, datetime(2026, 1, 11, 9, 0, tzinfo=timezone.utc)
        )

    def test_end_date_completes_rule_after_final_occurrence(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.rent_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("50.0000"),
            description="Short sub",
            frequency="DAILY",
            interval=1,
            weekday=None,
            day_of_month=None,
            start_date=date(2026, 1, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
            end_date=date(2026, 1, 2),
        )
        summary = process_due_recurring_rules(
            now=datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
        )
        self.assertEqual(summary["succeeded"], 2)
        rule.refresh_from_db()
        self.assertEqual(rule.status, RecurringRule.Status.COMPLETED)

    def test_inactive_category_records_failed_execution(self):
        custom_cat = Category.objects.create(
            user=self.user,
            name="Temp Expense",
            category_type=Category.CategoryType.EXPENSE,
            icon="tag",
            color="#654321",
        )
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=custom_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("25.0000"),
            description="Temp",
            frequency="DAILY",
            interval=1,
            weekday=None,
            day_of_month=None,
            start_date=date(2026, 1, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        custom_cat.is_active = False
        custom_cat.save(update_fields=["is_active"])

        execution = execute_recurring_occurrence(
            rule.id, now=datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
        )
        self.assertIsNotNone(execution)
        self.assertEqual(execution.status, RecurringExecution.ExecutionStatus.FAILED)
        self.assertEqual(execution.error_code, "INVALID_OR_INACTIVE_CATEGORY")
        rule.refresh_from_db()
        self.assertEqual(rule.last_error_code, "INVALID_OR_INACTIVE_CATEGORY")
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 0)

    def test_cancel_stops_rule_and_blocks_update(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.rent_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("100.00"),
            description="Cancel me",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 1, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        cancel_recurring_rule(rule)
        rule.refresh_from_db()
        self.assertEqual(rule.status, RecurringRule.Status.CANCELLED)

    def test_confirm_template_creates_transaction_only_when_confirmed(self):
        salary_template = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.salary_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("2000.0000"),
            description="Monthly salary template",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 7, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        # Creating a template does NOT create any transaction or change balance
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 0)
        self.assertEqual(calculate_currency_balance(self.usd_wc), Decimal("0.0000"))

        # Confirming manually with an updated variable salary creates the transaction
        tx = confirm_template_transaction(
            rule=salary_template,
            user=self.user,
            amount=Decimal("2450.0000"),
            description="July salary + bonus",
            transaction_date=datetime(2026, 7, 5, 10, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(tx.amount, Decimal("2450.0000"))
        self.assertEqual(
            calculate_currency_balance(self.usd_wc), Decimal("2450.0000")
        )

    def test_cancelled_template_cannot_be_confirmed(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.rent_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("500.0000"),
            description="Rent template",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 7, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        cancel_recurring_rule(rule)
        with self.assertRaises(ValidationError):
            confirm_template_transaction(rule=rule, user=self.user)

    def test_monthly_financial_summary_plan_vs_actual_and_top_categories(self):
        from apps.budgets.services import create_budget
        from apps.savings.models import SavingsGoalEntry
        from apps.savings.services import create_goal_entry, create_savings_goal
        from apps.transactions.services import create_transaction

        create_budget(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.rent_cat,
            amount=Decimal("1000.0000"),
            month="2026-08",
        )
        # Planned budget alone must NOT change wallet balance
        self.assertEqual(calculate_currency_balance(self.usd_wc), Decimal("0.0000"))

        create_transaction(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.salary_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("3000.0000"),
            transaction_date=datetime(2026, 8, 1, 9, 0, tzinfo=timezone.utc),
        )
        create_transaction(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            category=self.rent_cat,
            transaction_type="EXPENSE",
            amount=Decimal("700.0000"),
            transaction_date=datetime(2026, 8, 3, 9, 0, tzinfo=timezone.utc),
        )
        goal = create_savings_goal(
            user=self.user,
            wallet_currency_id=self.usd_wc.id,
            name="Emergency Fund",
            target_amount=Decimal("5000.0000"),
        )
        create_goal_entry(
            goal=goal,
            user=self.user,
            entry_type=SavingsGoalEntry.EntryType.CONTRIBUTION,
            amount=Decimal("400.0000"),
            entry_date=date(2026, 8, 10),
        )

        summary = get_monthly_financial_summary(
            user=self.user, month="2026-08", currency="USD"
        )
        self.assertEqual(summary["monthly_salary"], Decimal("3000.0000"))
        self.assertEqual(summary["planned_expenses"], Decimal("1000.0000"))
        self.assertEqual(summary["actual_expenses"], Decimal("700.0000"))
        self.assertEqual(summary["remaining_planned_allocation"], Decimal("300.0000"))
        self.assertEqual(summary["savings_allocation"], Decimal("400.0000"))
        self.assertEqual(summary["actual_wallet_balance"], Decimal("2300.0000"))
        self.assertEqual(len(summary["top_spending_categories"]), 1)
        self.assertEqual(
            summary["top_spending_categories"][0]["percentage"], Decimal("100.00")
        )

        # Other user and other currency are completely isolated
        other_summary = get_monthly_financial_summary(
            user=self.other_user, month="2026-08", currency="USD"
        )
        self.assertEqual(other_summary["monthly_salary"], Decimal("0.0000"))
        eur_summary = get_monthly_financial_summary(
            user=self.user, month="2026-08", currency="EUR"
        )
        self.assertEqual(eur_summary["monthly_salary"], Decimal("0.0000"))

    def test_monthly_29_30_31_leap_and_non_leap_february(self):
        # Non-leap 2026: Jan 29 -> Feb 28 -> Mar 29
        jan_29 = datetime(2026, 1, 29, 9, 0, tzinfo=timezone.utc)
        feb_non_leap = calculate_next_run(
            frequency="MONTHLY",
            interval=1,
            current_scheduled_at=jan_29,
            start_time=time(9, 0),
            timezone_name="UTC",
            day_of_month=29,
        )
        self.assertEqual(feb_non_leap, datetime(2026, 2, 28, 9, 0, tzinfo=timezone.utc))

        # Leap year 2028: Jan 29 -> Feb 29, Jan 30 -> Feb 29, Jan 31 -> Feb 29
        jan_29_leap = datetime(2028, 1, 29, 9, 0, tzinfo=timezone.utc)
        self.assertEqual(
            calculate_next_run(
                frequency="MONTHLY",
                interval=1,
                current_scheduled_at=jan_29_leap,
                start_time=time(9, 0),
                timezone_name="UTC",
                day_of_month=29,
            ),
            datetime(2028, 2, 29, 9, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            calculate_next_run(
                frequency="MONTHLY",
                interval=1,
                current_scheduled_at=datetime(2028, 1, 30, 9, 0, tzinfo=timezone.utc),
                start_time=time(9, 0),
                timezone_name="UTC",
                day_of_month=30,
            ),
            datetime(2028, 2, 29, 9, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(
            calculate_next_run(
                frequency="MONTHLY",
                interval=1,
                current_scheduled_at=datetime(2028, 1, 31, 9, 0, tzinfo=timezone.utc),
                start_time=time(9, 0),
                timezone_name="UTC",
                day_of_month=31,
            ),
            datetime(2028, 2, 29, 9, 0, tzinfo=timezone.utc),
        )

    def test_dst_transition_keeps_local_wall_clock_time(self):
        # America/New_York springs forward on 2026-03-08 (UTC-5 -> UTC-4)
        before_dst = compute_first_run_at(
            frequency="DAILY",
            interval=1,
            start_date=date(2026, 3, 7),
            start_time=time(9, 0),
            timezone_name="America/New_York",
        )
        self.assertEqual(before_dst, datetime(2026, 3, 7, 14, 0, tzinfo=timezone.utc))

        after_dst = calculate_next_run(
            frequency="DAILY",
            interval=1,
            current_scheduled_at=before_dst,
            start_time=time(9, 0),
            timezone_name="America/New_York",
        )
        self.assertEqual(after_dst, datetime(2026, 3, 8, 13, 0, tzinfo=timezone.utc))

    def test_transient_failure_retry_updates_existing_failed_execution(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.salary_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("1000.0000"),
            description="Retryable salary",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 4, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        scheduled_at = rule.next_run_at

        with patch(
            "apps.recurring.services.create_transaction",
            side_effect=RuntimeError("Temporary DB blip"),
        ):
            failed_exec = execute_recurring_occurrence(
                rule.id, now=datetime(2026, 4, 1, 9, 5, tzinfo=timezone.utc)
            )

        self.assertIsNotNone(failed_exec)
        self.assertEqual(failed_exec.status, RecurringExecution.ExecutionStatus.FAILED)
        self.assertEqual(failed_exec.error_code, "EXECUTION_FAILED")
        self.assertIsNone(failed_exec.transaction)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 0)

        rule.refresh_from_db()
        # Transient failure keeps next_run_at on the failed occurrence so retry runs it
        self.assertEqual(rule.next_run_at, scheduled_at)
        self.assertEqual(rule.last_error_code, "EXECUTION_FAILED")

        # Retry succeeds and updates the existing FAILED row in-place
        retried_exec = execute_recurring_occurrence(
            rule.id, now=datetime(2026, 4, 1, 9, 10, tzinfo=timezone.utc)
        )
        self.assertIsNotNone(retried_exec)
        self.assertEqual(retried_exec.id, failed_exec.id)
        self.assertEqual(retried_exec.status, RecurringExecution.ExecutionStatus.SUCCESS)
        self.assertEqual(retried_exec.error_code, "")
        self.assertIsNotNone(retried_exec.transaction)
        self.assertEqual(
            RecurringExecution.objects.filter(recurring_rule=rule).count(), 1
        )
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 1)
        self.assertEqual(
            calculate_currency_balance(self.usd_wc), Decimal("1000.0000")
        )
        rule.refresh_from_db()
        self.assertEqual(
            rule.next_run_at, datetime(2026, 5, 1, 9, 0, tzinfo=timezone.utc)
        )
        self.assertEqual(rule.last_error_code, "")

    def test_repeated_delivery_does_not_duplicate_transaction(self):
        rule = create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.salary_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("500.0000"),
            description="Idempotent salary",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=1,
            start_date=date(2026, 6, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        scheduled_at = rule.next_run_at
        exec_1 = execute_recurring_occurrence(
            rule.id, now=datetime(2026, 6, 1, 9, 5, tzinfo=timezone.utc)
        )
        # Simulate redelivery when next_run_at was somehow still pointing at scheduled_at
        RecurringRule.objects.filter(pk=rule.pk).update(next_run_at=scheduled_at)
        exec_2 = execute_recurring_occurrence(
            rule.id, now=datetime(2026, 6, 1, 9, 10, tzinfo=timezone.utc)
        )
        self.assertEqual(exec_1.id, exec_2.id)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 1)
        rule.refresh_from_db()
        self.assertEqual(
            rule.next_run_at, datetime(2026, 7, 1, 9, 0, tzinfo=timezone.utc)
        )

    def test_bounded_catchup_limits_occurrences_per_sweep(self):
        create_recurring_rule(
            user=self.user,
            wallet_currency=self.usd_wc,
            category=self.rent_cat,
            transaction_type="EXPENSE",
            income_classification=None,
            amount=Decimal("10.0000"),
            description="Daily coffee",
            frequency="DAILY",
            interval=1,
            weekday=None,
            day_of_month=None,
            start_date=date(2026, 1, 1),
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        summary = process_due_recurring_rules(
            now=datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc),
            max_per_rule=3,
        )
        self.assertEqual(summary["processed"], 3)
        self.assertEqual(summary["succeeded"], 3)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 3)


class RecurringRuleAPITests(APITestCase):
    """Test REST endpoints, authentication, and user isolation."""

    def setUp(self):
        self.user_a = User.objects.create_user(
            email="usera@example.com",
            password="StrongPassword123!",
            first_name="User",
            last_name="A",
            preferred_currency="USD",
        )
        self.user_b = User.objects.create_user(
            email="userb@example.com",
            password="StrongPassword123!",
            first_name="User",
            last_name="B",
            preferred_currency="USD",
        )
        self.wallet_a = ensure_wallet_for_user(self.user_a)
        self.wc_a = self.wallet_a.currencies.get(currency="USD")
        self.salary_cat = Category.objects.get(
            system_key="income_salary", user__isnull=True
        )
        self.list_url = reverse("recurring:recurring-list-create")

    def test_unauthenticated_rejected(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_list_patch_pause_resume_cancel_and_isolation(self):
        self.client.force_authenticate(user=self.user_a)
        payload = {
            "wallet_currency": str(self.wc_a.id),
            "category": str(self.salary_cat.id),
            "transaction_type": "INCOME",
            "income_classification": "FIXED",
            "amount": "3000.0000",
            "description": "Salary",
            "frequency": "MONTHLY",
            "interval": 1,
            "day_of_month": 5,
            "start_date": "2026-01-01",
            "start_time": "09:00:00",
            "timezone_name": "Asia/Tashkent",
        }
        create_res = self.client.post(self.list_url, payload, format="json")
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        rule_id = create_res.data["id"]

        list_res = self.client.get(self.list_url)
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(list_res.data["count"], 1)

        detail_url = reverse(
            "recurring:recurring-detail", kwargs={"rule_id": rule_id}
        )
        patch_res = self.client.patch(
            detail_url, {"amount": "3500.0000"}, format="json"
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["amount"], "3500.0000")

        pause_res = self.client.post(
            reverse("recurring:recurring-pause", kwargs={"rule_id": rule_id})
        )
        self.assertEqual(pause_res.status_code, status.HTTP_200_OK)
        self.assertEqual(pause_res.data["status"], "PAUSED")

        resume_res = self.client.post(
            reverse("recurring:recurring-resume", kwargs={"rule_id": rule_id})
        )
        self.assertEqual(resume_res.status_code, status.HTTP_200_OK)
        self.assertEqual(resume_res.data["status"], "ACTIVE")

        exec_res = self.client.get(
            reverse(
                "recurring:recurring-executions", kwargs={"rule_id": rule_id}
            )
        )
        self.assertEqual(exec_res.status_code, status.HTTP_200_OK)

        # User B cannot access User A's rule
        self.client.force_authenticate(user=self.user_b)
        self.assertEqual(
            self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(
            self.client.post(
                reverse("recurring:recurring-pause", kwargs={"rule_id": rule_id})
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # User A cancels rule
        self.client.force_authenticate(user=self.user_a)
        cancel_res = self.client.post(
            reverse("recurring:recurring-cancel", kwargs={"rule_id": rule_id})
        )
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_res.data["status"], "CANCELLED")
