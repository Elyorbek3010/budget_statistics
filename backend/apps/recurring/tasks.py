"""Celery tasks for recurring income and expense automation."""

from celery import shared_task

from .services import process_due_recurring_rules


@shared_task(name="apps.recurring.tasks.process_due_recurring_rules_task")
def process_due_recurring_rules_task() -> dict[str, int]:
    """Periodic Celery Beat task that processes due recurring rules."""
    return process_due_recurring_rules()
