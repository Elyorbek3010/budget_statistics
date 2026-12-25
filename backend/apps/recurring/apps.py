"""App configuration for recurring transactions."""

from django.apps import AppConfig


class RecurringConfig(AppConfig):
    """Configuration for the recurring app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.recurring"
    verbose_name = "Recurring Transactions"
