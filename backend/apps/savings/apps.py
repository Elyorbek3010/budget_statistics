from django.apps import AppConfig


class SavingsConfig(AppConfig):
    """Configuration for the savings goals application."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.savings"
    verbose_name = "Savings Goals"
