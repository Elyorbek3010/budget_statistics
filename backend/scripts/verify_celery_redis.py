"""Real Redis broker + Celery worker integration verification for recurring rules.

Usage (requires a running Redis broker and Celery worker with CELERY_TASK_ALWAYS_EAGER=False):
    python scripts/verify_celery_redis.py
"""

import os
import sys
import uuid
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "False"

import django  # noqa: E402

django.setup()

import redis  # noqa: E402
from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.categories.models import Category  # noqa: E402
from apps.recurring.models import RecurringExecution, RecurringRule  # noqa: E402
from apps.recurring.services import create_recurring_rule  # noqa: E402
from apps.recurring.tasks import process_due_recurring_rules_task  # noqa: E402
from apps.transactions.models import Transaction  # noqa: E402
from apps.transactions.services import calculate_currency_balance  # noqa: E402
from apps.wallets.services import ensure_wallet_for_user  # noqa: E402


def main() -> int:
    if settings.CELERY_TASK_ALWAYS_EAGER:
        raise RuntimeError(
            "CELERY_TASK_ALWAYS_EAGER must be False for real broker integration verification."
        )

    broker_client = redis.from_url(settings.CELERY_BROKER_URL)
    if not broker_client.ping():
        raise RuntimeError("Redis broker ping failed.")
    print("[OK] Redis broker reachable.")

    User = get_user_model()
    unique_email = f"celery-it-{uuid.uuid4().hex[:12]}@example.com"
    user = User.objects.create_user(
        email=unique_email,
        password="IntegrationTestPassword123!",
        first_name="Celery",
        last_name="Verifier",
        preferred_currency="USD",
    )

    try:
        wallet = ensure_wallet_for_user(user)
        usd_wc = wallet.currencies.get(currency="USD")
        income_cat = Category.objects.filter(
            category_type=Category.CategoryType.INCOME, user__isnull=True
        ).first()
        if income_cat is None:
            raise RuntimeError("No seeded system INCOME category found.")

        yesterday = timezone.now().date() - timedelta(days=1)
        rule = create_recurring_rule(
            user=user,
            wallet_currency=usd_wc,
            category=income_cat,
            transaction_type="INCOME",
            income_classification="FIXED",
            amount=Decimal("1234.5600"),
            description="Redis/Celery integration check",
            frequency="MONTHLY",
            interval=1,
            weekday=None,
            day_of_month=yesterday.day,
            start_date=yesterday,
            start_time=time(9, 0),
            timezone_name="UTC",
        )
        scheduled_at = rule.next_run_at

        # 1. Real broker dispatch -> real worker execution
        first_result = process_due_recurring_rules_task.delay()
        first_summary = first_result.get(timeout=30)
        print(f"[OK] First Celery worker execution completed: {first_summary}")

        txs = list(Transaction.objects.filter(user=user))
        assert len(txs) == 1, f"Expected 1 transaction, found {len(txs)}"
        tx = txs[0]
        assert tx.amount == Decimal("1234.5600"), f"Unexpected amount: {tx.amount}"

        executions = list(RecurringExecution.objects.filter(recurring_rule=rule))
        assert len(executions) == 1, f"Expected 1 execution, found {len(executions)}"
        execution = executions[0]
        assert execution.status == RecurringExecution.ExecutionStatus.SUCCESS
        assert execution.transaction_id == tx.id

        balance = calculate_currency_balance(usd_wc)
        assert balance == Decimal("1234.5600"), f"Unexpected balance: {balance}"
        print("[OK] Transaction, RecurringExecution link, and wallet balance verified.")

        # 2. Simulate repeated delivery of the exact same occurrence
        RecurringRule.objects.filter(pk=rule.pk).update(next_run_at=scheduled_at)
        second_result = process_due_recurring_rules_task.delay()
        second_summary = second_result.get(timeout=30)
        print(f"[OK] Repeated Celery delivery completed: {second_summary}")

        assert Transaction.objects.filter(user=user).count() == 1
        assert RecurringExecution.objects.filter(recurring_rule=rule).count() == 1
        assert calculate_currency_balance(usd_wc) == Decimal("1234.5600")
        print("[OK] Repeated delivery idempotency verified (no duplicate transaction).")
        return 0
    finally:
        # Clean up transactions first because WalletCurrency uses on_delete=PROTECT
        RecurringExecution.objects.filter(recurring_rule__user=user).delete()
        RecurringRule.objects.filter(user=user).delete()
        Transaction.objects.filter(user=user).delete()
        user.delete()


if __name__ == "__main__":
    raise SystemExit(main())
