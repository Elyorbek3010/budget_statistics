"""API views for the in-app notification center."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .serializers import (
    MarkAllReadSerializer,
    NotificationSerializer,
    UnreadCountSerializer,
)
from .services import (
    dismiss_notification,
    get_unread_notification_count,
    mark_all_notifications_read,
    mark_notification_read,
)


class NotificationListView(generics.ListAPIView):
    """List paginated notifications belonging to the authenticated user."""

    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        queryset = Notification.objects.filter(user=self.request.user).order_by(
            "-created_at"
        )
        include_dismissed = (
            self.request.query_params.get("include_dismissed", "false").lower()
            == "true"
        )
        if not include_dismissed:
            queryset = queryset.filter(is_dismissed=False)

        is_read_param = self.request.query_params.get("is_read")
        if is_read_param is not None:
            lowered = is_read_param.lower()
            if lowered == "true":
                queryset = queryset.filter(is_read=True)
            elif lowered == "false":
                queryset = queryset.filter(is_read=False)

        return queryset

    @extend_schema(
        summary="List notifications",
        parameters=[
            OpenApiParameter(name="is_read", type=bool, required=False),
            OpenApiParameter(
                name="include_dismissed", type=bool, required=False
            ),
        ],
        responses={200: NotificationSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class NotificationUnreadCountView(APIView):
    """Return unread non-dismissed notification count for the current user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get unread notification count",
        responses={200: UnreadCountSerializer},
    )
    def get(self, request):
        count = get_unread_notification_count(request.user)
        return Response({"unread_count": count})


class NotificationMarkReadView(APIView):
    """Mark a single notification as read idempotently."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Mark notification as read",
        request=None,
        responses={200: NotificationSerializer},
    )
    def post(self, request, notification_id):
        notification = get_object_or_404(
            Notification, id=notification_id, user=request.user
        )
        updated = mark_notification_read(notification=notification)
        return Response(NotificationSerializer(updated).data)


class NotificationMarkAllReadView(APIView):
    """Mark all visible unread notifications as read."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Mark all notifications as read",
        request=None,
        responses={200: MarkAllReadSerializer},
    )
    def post(self, request):
        updated_count = mark_all_notifications_read(user=request.user)
        return Response({"updated_count": updated_count})


class NotificationDismissView(APIView):
    """Dismiss a notification idempotently without deleting its record."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Dismiss notification",
        request=None,
        responses={200: NotificationSerializer},
    )
    def post(self, request, notification_id):
        notification = get_object_or_404(
            Notification, id=notification_id, user=request.user
        )
        updated = dismiss_notification(notification=notification)
        return Response(NotificationSerializer(updated).data)

    @extend_schema(
        summary="Soft-dismiss notification",
        responses={200: NotificationSerializer},
    )
    def delete(self, request, notification_id):
        notification = get_object_or_404(
            Notification, id=notification_id, user=request.user
        )
        updated = dismiss_notification(notification=notification)
        return Response(
            NotificationSerializer(updated).data, status=status.HTTP_200_OK
        )
