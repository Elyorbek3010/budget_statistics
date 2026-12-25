"""REST API views for monthly category budgets."""

from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
)
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.wallets.models import WalletCurrency
from .models import Budget
from .serializers import (
    BudgetCreateSerializer,
    BudgetProgressSerializer,
    BudgetUpdateSerializer,
)
from .services import (
    attach_budget_progress,
    create_budget,
    deactivate_budget,
    parse_month_to_period_start,
    update_budget,
)


class BudgetListCreateView(APIView):
    """List current user's budgets or create a monthly category budget."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Budgets"],
        summary="List monthly budgets with spending progress",
        parameters=[
            OpenApiParameter(
                name="month",
                type=OpenApiTypes.STR,
                required=False,
                description="Filter by month (YYYY-MM).",
            ),
            OpenApiParameter(
                name="currency",
                type=OpenApiTypes.STR,
                enum=["UZS", "USD", "EUR", "RUB"],
                required=False,
            ),
            OpenApiParameter(
                name="category",
                type=OpenApiTypes.UUID,
                required=False,
            ),
            OpenApiParameter(
                name="is_active",
                type=OpenApiTypes.BOOL,
                required=False,
            ),
            OpenApiParameter(
                name="tz",
                type=OpenApiTypes.STR,
                required=False,
            ),
        ],
        responses={
            200: BudgetProgressSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter parameter"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        queryset = Budget.objects.select_related(
            "wallet_currency", "category"
        ).filter(user=request.user)

        month_param = request.query_params.get("month")
        if month_param:
            period_start = parse_month_to_period_start(month_param)
            queryset = queryset.filter(period_start=period_start)

        currency_param = request.query_params.get("currency")
        if currency_param:
            code = currency_param.strip().upper()
            if code not in WalletCurrency.Currency.values:
                return Response(
                    {"currency": "Unsupported currency code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(wallet_currency__currency=code)

        category_param = request.query_params.get("category")
        if category_param:
            queryset = queryset.filter(category_id=category_param)

        is_active_param = request.query_params.get("is_active")
        if is_active_param is not None:
            lowered = is_active_param.strip().lower()
            if lowered in {"true", "1"}:
                queryset = queryset.filter(is_active=True)
            elif lowered in {"false", "0"}:
                queryset = queryset.filter(is_active=False)
            else:
                return Response(
                    {"is_active": "Invalid boolean value."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        enriched = attach_budget_progress(
            list(queryset),
            user=request.user,
            tz_name=request.query_params.get("tz"),
        )
        return Response(
            BudgetProgressSerializer(enriched, many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Budgets"],
        summary="Create a monthly category budget",
        request=BudgetCreateSerializer,
        responses={
            201: BudgetProgressSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = BudgetCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        budget = create_budget(
            user=request.user,
            wallet_currency_id=data["wallet_currency"],
            category=data["category"],
            amount=data["amount"],
            month=data["month"],
        )
        enriched = attach_budget_progress(
            [budget],
            user=request.user,
            tz_name=request.query_params.get("tz"),
        )[0]
        return Response(
            BudgetProgressSerializer(enriched).data,
            status=status.HTTP_201_CREATED,
        )


class BudgetDetailView(APIView):
    """Retrieve, update, or soft-deactivate a budget owned by the current user."""

    permission_classes = [IsAuthenticated]

    def _get_budget(self, request: Request, budget_id: str) -> Budget:
        return get_object_or_404(
            Budget.objects.select_related("wallet_currency", "category"),
            id=budget_id,
            user=request.user,
        )

    @extend_schema(
        tags=["Budgets"],
        summary="Retrieve budget with spending progress",
        responses={
            200: BudgetProgressSerializer,
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Budget not found"),
        },
    )
    def get(self, request: Request, budget_id: str) -> Response:
        budget = self._get_budget(request, budget_id)
        enriched = attach_budget_progress(
            [budget],
            user=request.user,
            tz_name=request.query_params.get("tz"),
        )[0]
        return Response(
            BudgetProgressSerializer(enriched).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Budgets"],
        summary="Update budget amount or active status",
        request=BudgetUpdateSerializer,
        responses={
            200: BudgetProgressSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Budget not found"),
        },
    )
    def patch(self, request: Request, budget_id: str) -> Response:
        budget = self._get_budget(request, budget_id)
        serializer = BudgetUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        updated = update_budget(
            budget=budget,
            amount=data.get("amount"),
            is_active=data.get("is_active"),
        )
        enriched = attach_budget_progress(
            [updated],
            user=request.user,
            tz_name=request.query_params.get("tz"),
        )[0]
        return Response(
            BudgetProgressSerializer(enriched).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Budgets"],
        summary="Deactivate (soft-delete) a budget",
        responses={
            200: BudgetProgressSerializer,
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Budget not found"),
        },
    )
    def delete(self, request: Request, budget_id: str) -> Response:
        budget = self._get_budget(request, budget_id)
        deactivated = deactivate_budget(budget)
        enriched = attach_budget_progress(
            [deactivated],
            user=request.user,
            tz_name=request.query_params.get("tz"),
        )[0]
        return Response(
            BudgetProgressSerializer(enriched).data,
            status=status.HTTP_200_OK,
        )
