"""Serializers for in-app notifications."""

from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Read serializer for user notifications."""

    class Meta:
        model = Notification
        fields = (
            "id",
            "notification_type",
            "title_key",
            "message_key",
            "payload",
            "action_url",
            "is_read",
            "read_at",
            "is_dismissed",
            "dismissed_at",
            "created_at",
        )
        read_only_fields = fields


class UnreadCountSerializer(serializers.Serializer):
    """Response serializer for unread notification count."""

    unread_count = serializers.IntegerField()


class MarkAllReadSerializer(serializers.Serializer):
    """Response serializer for mark-all-read action."""

    updated_count = serializers.IntegerField()
