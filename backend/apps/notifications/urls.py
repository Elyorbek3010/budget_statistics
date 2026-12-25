"""URL routes for notification endpoints."""

from django.urls import path

from .views import (
    NotificationDismissView,
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationUnreadCountView,
)

app_name = "notifications"

urlpatterns = [
    path(
        "notifications/",
        NotificationListView.as_view(),
        name="notification-list",
    ),
    path(
        "notifications/unread-count/",
        NotificationUnreadCountView.as_view(),
        name="notification-unread-count",
    ),
    path(
        "notifications/read-all/",
        NotificationMarkAllReadView.as_view(),
        name="notification-read-all",
    ),
    path(
        "notifications/<uuid:notification_id>/read/",
        NotificationMarkReadView.as_view(),
        name="notification-mark-read",
    ),
    path(
        "notifications/<uuid:notification_id>/dismiss/",
        NotificationDismissView.as_view(),
        name="notification-dismiss",
    ),
    path(
        "notifications/<uuid:notification_id>/",
        NotificationDismissView.as_view(),
        name="notification-soft-delete",
    ),
]
