"""REST API views for savings goals and goal entries."""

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
from .models import SavingsGoal, SavingsGoalEntry
from .serializers import (
    SavingsGoalCreateSerializer,
    SavingsGoalEntryCreateSerializer,
    SavingsGoalEntrySerializer,
    SavingsGoalProgressSerializer,
    SavingsGoalUpdateSerializer,
)
from .services import (
    archive_savings_goal,
    attach_goal_progress,
    create_goal_entry,
    create_savings_goal,
    update_savings_goal,
    void_goal_entry,
)


class SavingsGoalListCreateView(APIView):
    """List user's savings goals or create a new goal."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Savings Goals"],
        summary="List savings goals with progress",
        description=(
            "Savings goal entries track allocated savings only and do not modify "
            "wallet balances or transaction analytics."
        ),
        parameters=[
            OpenApiParameter(
                name="currency",
                type=OpenApiTypes.STR,
                enum=["UZS", "USD", "EUR", "RUB"],
                required=False,
            ),
            OpenApiParameter(
                name="status",
                type=OpenApiTypes.STR,
                enum=["ACTIVE", "COMPLETED", "ARCHIVED"],
                required=False,
            ),
        ],
        responses={
            200: SavingsGoalProgressSerializer(many=True),
            400: OpenApiResponse(description="Invalid filter parameter"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        queryset = SavingsGoal.objects.select_related("wallet_currency").filter(
            user=request.user
        )

        currency_param = request.query_params.get("currency")
        if currency_param:
            code = currency_param.strip().upper()
            if code not in WalletCurrency.Currency.values:
                return Response(
                    {"currency": "Unsupported currency code."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            queryset = queryset.filter(wallet_currency__currency=code)

        enriched = attach_goal_progress(list(queryset))

        status_param = request.query_params.get("status")
        if status_param:
            target_status = status_param.strip().upper()
            if target_status not in {"ACTIVE", "COMPLETED", "ARCHIVED"}:
                return Response(
                    {"status": "Invalid status. Use ACTIVE, COMPLETED, or ARCHIVED."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            enriched = [g for g in enriched if g["status"] == target_status]

        return Response(
            SavingsGoalProgressSerializer(enriched, many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Savings Goals"],
        summary="Create a savings goal",
        request=SavingsGoalCreateSerializer,
        responses={
            201: SavingsGoalProgressSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = SavingsGoalCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        goal = create_savings_goal(
            user=request.user,
            wallet_currency_id=data["wallet_currency"],
            name=data["name"],
            description=data.get("description", ""),
            target_amount=data["target_amount"],
            target_date=data.get("target_date"),
        )
        enriched = attach_goal_progress([goal])[0]
        return Response(
            SavingsGoalProgressSerializer(enriched).data,
            status=status.HTTP_201_CREATED,
        )


class SavingsGoalDetailView(APIView):
    """Retrieve, update, or archive a user's savings goal."""

    permission_classes = [IsAuthenticated]

    def _get_goal(self, request: Request, goal_id: str) -> SavingsGoal:
        return get_object_or_404(
            SavingsGoal.objects.select_related("wallet_currency"),
            id=goal_id,
            user=request.user,
        )

    @extend_schema(
        tags=["Savings Goals"],
        summary="Retrieve savings goal details",
        responses={
            200: SavingsGoalProgressSerializer,
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Savings goal not found"),
        },
    )
    def get(self, request: Request, goal_id: str) -> Response:
        goal = self._get_goal(request, goal_id)
        enriched = attach_goal_progress([goal])[0]
        return Response(
            SavingsGoalProgressSerializer(enriched).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Savings Goals"],
        summary="Update savings goal",
        request=SavingsGoalUpdateSerializer,
        responses={
            200: SavingsGoalProgressSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Savings goal not found"),
        },
    )
    def patch(self, request: Request, goal_id: str) -> Response:
        goal = self._get_goal(request, goal_id)
        serializer = SavingsGoalUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        updated = update_savings_goal(
            goal=goal,
            name=data.get("name"),
            description=data.get("description"),
            target_amount=data.get("target_amount"),
            target_date=data.get("target_date"),
            target_date_provided="target_date" in data,
            is_archived=data.get("is_archived"),
        )
        enriched = attach_goal_progress([updated])[0]
        return Response(
            SavingsGoalProgressSerializer(enriched).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Savings Goals"],
        summary="Archive savings goal (soft-delete)",
        responses={
            200: SavingsGoalProgressSerializer,
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Savings goal not found"),
        },
    )
    def delete(self, request: Request, goal_id: str) -> Response:
        goal = self._get_goal(request, goal_id)
        archived = archive_savings_goal(goal)
        enriched = attach_goal_progress([archived])[0]
        return Response(
            SavingsGoalProgressSerializer(enriched).data,
            status=status.HTTP_200_OK,
        )


class SavingsGoalEntryListCreateView(APIView):
    """List or create contribution/withdrawal entries for a savings goal."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Savings Goals"],
        summary="List savings goal entries",
        responses={
            200: SavingsGoalEntrySerializer(many=True),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Savings goal not found"),
        },
    )
    def get(self, request: Request, goal_id: str) -> Response:
        goal = get_object_or_404(SavingsGoal, id=goal_id, user=request.user)
        entries = SavingsGoalEntry.objects.filter(savings_goal=goal)
        return Response(
            SavingsGoalEntrySerializer(entries, many=True).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Savings Goals"],
        summary="Record contribution or withdrawal for a savings goal",
        description=(
            "Allocates or withdraws tracked savings for the goal. "
            "Does not create wallet transactions or alter wallet balances."
        ),
        request=SavingsGoalEntryCreateSerializer,
        responses={
            201: SavingsGoalEntrySerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Savings goal not found"),
        },
    )
    def post(self, request: Request, goal_id: str) -> Response:
        goal = get_object_or_404(SavingsGoal, id=goal_id, user=request.user)
        serializer = SavingsGoalEntryCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        entry = create_goal_entry(
            goal=goal,
            user=request.user,
            entry_type=data["entry_type"],
            amount=data["amount"],
            entry_date=data["entry_date"],
            description=data.get("description", ""),
        )
        return Response(
            SavingsGoalEntrySerializer(entry).data,
            status=status.HTTP_201_CREATED,
        )


class SavingsGoalEntryDetailView(APIView):
    """Void a savings goal entry safely."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Savings Goals"],
        summary="Void (soft-delete) a savings goal entry",
        responses={
            200: SavingsGoalEntrySerializer,
            400: OpenApiResponse(
                description="Cannot void entry (already voided or negative balance)"
            ),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="Goal or entry not found"),
        },
    )
    def delete(
        self, request: Request, goal_id: str, entry_id: str
    ) -> Response:
        goal = get_object_or_404(SavingsGoal, id=goal_id, user=request.user)
        entry = get_object_or_404(
            SavingsGoalEntry, id=entry_id, savings_goal=goal
        )
        voided = void_goal_entry(goal=goal, entry=entry, user=request.user)
        return Response(
            SavingsGoalEntrySerializer(voided).data,
            status=status.HTTP_200_OK,
        )
