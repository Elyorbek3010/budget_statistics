"""Django admin registration for notifications."""

from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin view for in-app notifications."""

    list_display = (
        "id",
        "user",
        "notification_type",
        "event_key",
        "is_read",
        "is_dismissed",
        "created_at",
    )
    list_filter = ("notification_type", "is_read", "is_dismissed")
    search_fields = ("user__email", "event_key", "title_key")
    readonly_fields = (
        "id",
        "user",
        "notification_type",
        "title_key",
        "message_key",
        "payload",
        "action_url",
        "event_key",
        "read_at",
        "dismissed_at",
        "created_at",
    )
