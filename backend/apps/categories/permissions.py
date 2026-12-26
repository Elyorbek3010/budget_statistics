"""Permissions for system and custom category endpoints."""

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView
from .models import Category


class IsCustomCategoryOwner(BasePermission):
    """Allow mutations only on custom categories owned by the authenticated user."""

    message = "System categories cannot be modified or deleted."

    def has_object_permission(
        self, request: Request, _view: APIView, obj: Category
    ) -> bool:
        if obj.user_id is None:
            return False
        return bool(
            request.user
            and request.user.is_authenticated
            and obj.user_id == request.user.id
        )
