"""Object-level ownership permissions for wallet resources."""

from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView
from .models import WalletCurrency


class IsWalletCurrencyOwner(BasePermission):
    """Ensure a WalletCurrency belongs to the authenticated user's wallet."""

    def has_object_permission(
        self, request: Request, _view: APIView, obj: WalletCurrency
    ) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and obj.wallet.user_id == request.user.id
        )
