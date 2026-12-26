"""API views for recurring transaction rules and execution logs."""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import RecurringExecution, RecurringRule
from .serializers import (
    RecurringExecutionSerializer,
    RecurringRuleCreateSerializer,
    RecurringRuleSerializer,
    RecurringRuleUpdateSerializer,
    TemplateConfirmSerializer,
)
from .services import (
    cancel_recurring_rule,
    confirm_template_transaction,
    create_recurring_rule,
    get_monthly_financial_summary,
    pause_recurring_rule,
    resume_recurring_rule,
    update_recurring_rule,
)
from apps.transactions.serializers import TransactionSerializer


class RecurringRuleListCreateView(generics.ListCreateAPIView):
    """List or create recurring transaction rules for the authenticated user."""

    permission_classes = [IsAuthenticated]
    serializer_class = RecurringRuleSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return RecurringRule.objects.none()
        queryset = (
            RecurringRule.objects.filter(user=self.request.user)
            .select_related("wallet_currency", "category")
            .order_by("next_run_at", "-created_at")
        )
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param.upper())

        tx_type = self.request.query_params.get("transaction_type")
        if tx_type:
            queryset = queryset.filter(transaction_type=tx_type.upper())

        frequency = self.request.query_params.get("frequency")
        if frequency:
            queryset = queryset.filter(frequency=frequency.upper())

        currency = self.request.query_params.get("currency")
        if currency:
            queryset = queryset.filter(
                wallet_currency__currency=currency.upper()
            )

        return queryset

    @extend_schema(
        summary="List recurring rules",
        parameters=[
            OpenApiParameter(name="status", type=str, required=False),
            OpenApiParameter(name="transaction_type", type=str, required=False),
            OpenApiParameter(name="frequency", type=str, required=False),
            OpenApiParameter(name="currency", type=str, required=False),
        ],
        responses={200: RecurringRuleSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create recurring rule",
        request=RecurringRuleCreateSerializer,
        responses={201: RecurringRuleSerializer},
    )
    def post(self, request, *args, **kwargs):
        serializer = RecurringRuleCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        rule = create_recurring_rule(
            user=request.user,
            **serializer.validated_data,
        )
        output = RecurringRuleSerializer(rule)
        return Response(output.data, status=status.HTTP_201_CREATED)


class RecurringRuleDetailView(APIView):
    """Retrieve or update a single recurring rule owned by the current user."""

    permission_classes = [IsAuthenticated]

    def _get_rule(self, request, rule_id):
        return get_object_or_404(
            RecurringRule.objects.select_related("wallet_currency", "category"),
            id=rule_id,
            user=request.user,
        )

    @extend_schema(
        summary="Retrieve recurring rule",
        responses={200: RecurringRuleSerializer},
    )
    def get(self, request, rule_id):
        rule = self._get_rule(request, rule_id)
        return Response(RecurringRuleSerializer(rule).data)

    @extend_schema(
        summary="Update recurring rule",
        request=RecurringRuleUpdateSerializer,
        responses={200: RecurringRuleSerializer},
    )
    def patch(self, request, rule_id):
        rule = self._get_rule(request, rule_id)
        serializer = RecurringRuleUpdateSerializer(
            data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        updated = update_recurring_rule(
            rule=rule, data=serializer.validated_data
        )
        return Response(RecurringRuleSerializer(updated).data)


class RecurringRulePauseView(APIView):
    """Pause an active recurring rule."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Pause recurring rule",
        request=None,
        responses={200: RecurringRuleSerializer},
    )
    def post(self, request, rule_id):
        rule = get_object_or_404(
            RecurringRule.objects.select_related("wallet_currency", "category"),
            id=rule_id,
            user=request.user,
        )
        paused = pause_recurring_rule(rule)
        return Response(RecurringRuleSerializer(paused).data)


class RecurringRuleResumeView(APIView):
    """Resume a paused recurring rule without generating missed occurrences."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Resume recurring rule",
        request=None,
        responses={200: RecurringRuleSerializer},
    )
    def post(self, request, rule_id):
        rule = get_object_or_404(
            RecurringRule.objects.select_related("wallet_currency", "category"),
            id=rule_id,
            user=request.user,
        )
        resumed = resume_recurring_rule(rule)
        return Response(RecurringRuleSerializer(resumed).data)


class RecurringRuleCancelView(APIView):
    """Cancel a recurring rule permanently."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Cancel recurring rule",
        request=None,
        responses={200: RecurringRuleSerializer},
    )
    def post(self, request, rule_id):
        rule = get_object_or_404(
            RecurringRule.objects.select_related("wallet_currency", "category"),
            id=rule_id,
            user=request.user,
        )
        cancelled = cancel_recurring_rule(rule)
        return Response(RecurringRuleSerializer(cancelled).data)


class RecurringExecutionListView(generics.ListAPIView):
    """List execution history entries for a recurring rule owned by the current user."""

    permission_classes = [IsAuthenticated]
    serializer_class = RecurringExecutionSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return RecurringExecution.objects.none()
        rule = get_object_or_404(
            RecurringRule,
            id=self.kwargs["rule_id"],
            user=self.request.user,
        )
        return RecurringExecution.objects.filter(
            recurring_rule=rule
        ).order_by("-scheduled_for", "-created_at")

    @extend_schema(
        summary="List recurring rule executions",
        responses={200: RecurringExecutionSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class RecurringRuleConfirmView(APIView):
    """Manually confirm a saved income/expense template to record a real Transaction."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Confirm saved template as an actual transaction",
        request=TemplateConfirmSerializer,
        responses={201: TransactionSerializer},
    )
    def post(self, request, rule_id):
        rule = get_object_or_404(
            RecurringRule.objects.select_related("wallet_currency", "category"),
            id=rule_id,
            user=request.user,
        )
        serializer = TemplateConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tx = confirm_template_transaction(
            rule=rule,
            user=request.user,
            **serializer.validated_data,
        )
        return Response(TransactionSerializer(tx).data, status=status.HTTP_201_CREATED)


class MonthlyFinancialSummaryView(APIView):
    """Return monthly salary, planned vs actual expenses, savings, and top categories."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get monthly plan vs actual financial summary",
        parameters=[
            OpenApiParameter(name="month", type=str, required=False),
            OpenApiParameter(name="currency", type=str, required=False),
        ],
    )
    def get(self, request):
        from django.utils import timezone

        month = request.query_params.get(
            "month", timezone.now().strftime("%Y-%m")
        )
        currency = request.query_params.get(
            "currency", getattr(request.user, "preferred_currency", "UZS")
        )
        summary = get_monthly_financial_summary(
            user=request.user,
            month=month,
            currency=currency,
        )
        return Response(summary, status=status.HTTP_200_OK)
