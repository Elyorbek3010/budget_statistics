"""REST API views for Transaction ledger management."""

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import generics, status
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from .filters import TransactionFilter
from .models import Transaction
from .permissions import IsTransactionOwner
from .serializers import (
    TransactionCreateSerializer,
    TransactionSerializer,
    TransactionUpdateSerializer,
)
from .services import (
    create_transaction,
    update_transaction,
    void_transaction,
)


class TransactionListCreateView(generics.ListCreateAPIView):
    """List current user's transactions or create a new income/expense transaction."""

    permission_classes = [IsAuthenticated]
    serializer_class = TransactionSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = TransactionFilter
    search_fields = ["description"]
    ordering_fields = ["transaction_date", "created_at", "amount"]
    ordering = ["-transaction_date", "-created_at"]

    def get_queryset(self) -> QuerySet[Transaction]:
        if getattr(self, "swagger_fake_view", False):
            return Transaction.objects.none()
        return Transaction.objects.select_related(
            "wallet_currency",
            "category",
        ).filter(user=self.request.user)

    @extend_schema(
        tags=["Transactions"],
        summary="List transactions",
        responses={
            200: TransactionSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter parameters"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request, *args: object, **kwargs: object) -> Response:
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Transactions"],
        summary="Create a transaction",
        request=TransactionCreateSerializer,
        responses={
            201: TransactionSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
        examples=[
            OpenApiExample(
                "IncomeExample",
                value={
                    "wallet_currency": "22222222-2222-2222-2222-222222222222",
                    "category": "33333333-3333-3333-3333-333333333333",
                    "transaction_type": "INCOME",
                    "income_classification": "FIXED",
                    "amount": "5000000.0000",
                    "description": "Monthly salary",
                    "transaction_date": "2026-12-25T10:00:00Z",
                },
                request_only=True,
            ),
            OpenApiExample(
                "ExpenseExample",
                value={
                    "wallet_currency": "22222222-2222-2222-2222-222222222222",
                    "category": "44444444-4444-4444-4444-444444444444",
                    "transaction_type": "EXPENSE",
                    "amount": "125000.0000",
                    "description": "Grocery shopping",
                    "transaction_date": "2026-12-25T12:30:00Z",
                },
                request_only=True,
            ),
        ],
    )
    def post(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = TransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        tx = create_transaction(
            user=request.user,
            wallet_currency_id=data["wallet_currency"],
            category=data["category"],
            transaction_type=data["transaction_type"],
            income_classification=data.get("income_classification"),
            amount=data["amount"],
            description=data.get("description", ""),
            transaction_date=data["transaction_date"],
        )
        return Response(
            TransactionSerializer(tx).data,
            status=status.HTTP_201_CREATED,
        )


class TransactionDetailView(APIView):
    """Retrieve, update, or void a transaction belonging to the current user."""

    permission_classes = [IsAuthenticated, IsTransactionOwner]

    def _get_transaction(self, request: Request, transaction_id: str) -> Transaction:
        tx = get_object_or_404(
            Transaction.objects.select_related("wallet_currency", "category"),
            id=transaction_id,
            user=request.user,
        )
        self.check_object_permissions(request, tx)
        return tx

    @extend_schema(
        tags=["Transactions"],
        summary="Retrieve a transaction",
        responses={
            200: TransactionSerializer,
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Transaction not found"),
        },
    )
    def get(self, request: Request, transaction_id: str) -> Response:
        tx = self._get_transaction(request, transaction_id)
        return Response(TransactionSerializer(tx).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Transactions"],
        summary="Update a non-voided transaction",
        request=TransactionUpdateSerializer,
        responses={
            200: TransactionSerializer,
            400: OpenApiResponse(description="Validation error or transaction is voided"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Transaction not found"),
        },
    )
    def patch(self, request: Request, transaction_id: str) -> Response:
        tx = self._get_transaction(request, transaction_id)
        serializer = TransactionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        updated = update_transaction(
            tx=tx,
            user=request.user,
            wallet_currency_id=data.get("wallet_currency"),
            category=data.get("category"),
            transaction_type=data.get("transaction_type"),
            income_classification=data.get("income_classification"),
            income_classification_provided="income_classification" in data,
            amount=data.get("amount"),
            description=data.get("description"),
            transaction_date=data.get("transaction_date"),
        )
        return Response(
            TransactionSerializer(updated).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Transactions"],
        summary="Void (soft-delete) a transaction",
        responses={
            200: TransactionSerializer,
            400: OpenApiResponse(description="Transaction is already voided"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Transaction not found"),
        },
    )
    def delete(self, request: Request, transaction_id: str) -> Response:
        tx = self._get_transaction(request, transaction_id)
        voided = void_transaction(tx=tx, user=request.user)
        return Response(
            TransactionSerializer(voided).data,
            status=status.HTTP_200_OK,
        )
