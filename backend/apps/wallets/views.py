"""REST API views for Wallet and WalletCurrency management."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.transactions.services import get_wallet_currencies_with_balances
from .models import WalletCurrency
from .permissions import IsWalletCurrencyOwner
from .serializers import (
    WalletCurrencyCreateSerializer,
    WalletCurrencySerializer,
    WalletCurrencyUpdateSerializer,
    WalletSerializer,
    WalletUpdateSerializer,
)
from .services import (
    add_currency_to_wallet,
    ensure_wallet_for_user,
    update_wallet_currency,
)


class MainWalletView(APIView):
    """Retrieve or rename the authenticated user's single main wallet."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Wallet"],
        summary="Retrieve main wallet",
        responses={
            200: WalletSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
        examples=[
            OpenApiExample(
                "MainWalletResponse",
                value={
                    "id": "11111111-1111-1111-1111-111111111111",
                    "name": "Main Wallet",
                    "currencies": [
                        {
                            "id": "22222222-2222-2222-2222-222222222222",
                            "currency": "UZS",
                            "opening_balance": "5000000.0000",
                            "is_active": True,
                            "created_at": "2026-12-25T10:00:00Z",
                            "updated_at": "2026-12-25T10:00:00Z",
                        }
                    ],
                    "created_at": "2026-12-25T10:00:00Z",
                    "updated_at": "2026-12-25T10:00:00Z",
                },
                response_only=True,
            )
        ],
    )
    def get(self, request: Request) -> Response:
        wallet = ensure_wallet_for_user(request.user)
        currencies = get_wallet_currencies_with_balances(wallet)
        data = WalletSerializer(wallet).data
        data["currencies"] = WalletCurrencySerializer(currencies, many=True).data
        return Response(data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Wallet"],
        summary="Update main wallet name",
        request=WalletUpdateSerializer,
        responses={
            200: WalletSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def patch(self, request: Request) -> Response:
        wallet = ensure_wallet_for_user(request.user)
        serializer = WalletUpdateSerializer(
            instance=wallet,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        currencies = get_wallet_currencies_with_balances(wallet)
        data = WalletSerializer(wallet).data
        data["currencies"] = WalletCurrencySerializer(currencies, many=True).data
        return Response(data, status=status.HTTP_200_OK)


class WalletCurrencyCreateView(APIView):
    """Add a supported currency entry to the authenticated user's main wallet."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Wallet"],
        summary="Add supported currency to main wallet",
        request=WalletCurrencyCreateSerializer,
        responses={
            201: WalletCurrencySerializer,
            400: OpenApiResponse(
                description="Unsupported currency, duplicate currency, or invalid balance"
            ),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def post(self, request: Request) -> Response:
        wallet = ensure_wallet_for_user(request.user)
        serializer = WalletCurrencyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        wallet_currency = add_currency_to_wallet(
            wallet=wallet,
            currency=serializer.validated_data["currency"],
            opening_balance=serializer.validated_data.get("opening_balance", 0),
        )
        return Response(
            WalletCurrencySerializer(wallet_currency).data,
            status=status.HTTP_201_CREATED,
        )


class WalletCurrencyDetailView(APIView):
    """Update opening_balance or is_active for a currency in the user's wallet."""

    permission_classes = [IsAuthenticated, IsWalletCurrencyOwner]

    @extend_schema(
        tags=["Wallet"],
        summary="Update wallet currency opening balance or active status",
        request=WalletCurrencyUpdateSerializer,
        responses={
            200: WalletCurrencySerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Wallet currency not found"),
        },
    )
    def patch(self, request: Request, currency_id: str) -> Response:
        wallet_currency = get_object_or_404(
            WalletCurrency.objects.select_related("wallet"),
            id=currency_id,
            wallet__user=request.user,
        )
        self.check_object_permissions(request, wallet_currency)

        serializer = WalletCurrencyUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        updated = update_wallet_currency(
            wallet_currency=wallet_currency,
            opening_balance=serializer.validated_data.get("opening_balance"),
            is_active=serializer.validated_data.get("is_active"),
        )
        return Response(
            WalletCurrencySerializer(updated).data,
            status=status.HTTP_200_OK,
        )
