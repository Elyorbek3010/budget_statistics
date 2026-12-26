"""In-app notification models for SALARYFLOW."""

import uuid
from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Persistent, localized, idempotent in-app notification for a user."""

    class NotificationType(models.TextChoices):
        BUDGET_WARNING = "BUDGET_WARNING", "Budget Warning"
        BUDGET_REACHED = "BUDGET_REACHED", "Budget Reached"
        BUDGET_EXCEEDED = "BUDGET_EXCEEDED", "Budget Exceeded"
        RECURRING_SUCCESS = "RECURRING_SUCCESS", "Recurring Success"
        RECURRING_FAILURE = "RECURRING_FAILURE", "Recurring Failure"
        SAVINGS_MILESTONE = "SAVINGS_MILESTONE", "Savings Milestone"
        SAVINGS_COMPLETED = "SAVINGS_COMPLETED", "Savings Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=32,
        choices=NotificationType.choices,
    )
    title_key = models.CharField(max_length=120)
    message_key = models.CharField(max_length=120)
    payload = models.JSONField(default=dict, blank=True)
    action_url = models.CharField(max_length=255, blank=True, default="")
    event_key = models.CharField(max_length=180)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    is_dismissed = models.BooleanField(default=False)
    dismissed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "notification"
        verbose_name_plural = "notifications"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_key"],
                name="unique_notification_event_per_user",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_read=True, read_at__isnull=False)
                    | models.Q(is_read=False, read_at__isnull=True)
                ),
                name="notification_read_timestamp_consistency",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_dismissed=True, dismissed_at__isnull=False)
                    | models.Q(is_dismissed=False, dismissed_at__isnull=True)
                ),
                name="notification_dismissed_timestamp_consistency",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="notif_user_created_idx",
            ),
            models.Index(
                fields=["user", "is_read", "is_dismissed"],
                name="notif_user_read_dism_idx",
            ),
            models.Index(
                fields=["user", "is_dismissed", "-created_at"],
                name="notif_user_dism_created_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.notification_type} ({self.user_id}) [{self.event_key}]"
