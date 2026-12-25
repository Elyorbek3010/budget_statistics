"""Object-level ownership permissions for transaction endpoints."""

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView
from .models import Transaction


class IsTransactionOwner(BasePermission):
    """Ensure a Transaction belongs to the authenticated user."""

    def has_object_permission(
        self, request: Request, _view: APIView, obj: Transaction
    ) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and obj.user_id == request.user.id
        )
