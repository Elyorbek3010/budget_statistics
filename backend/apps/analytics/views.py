"""REST API views for financial analytics and reporting."""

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
from .serializers import (
    AnalyticsCategoryBreakdownSerializer,
    AnalyticsComparisonSerializer,
    AnalyticsOverviewSerializer,
    AnalyticsTrendsSerializer,
)
from .services import (
    get_category_analytics,
    get_overview_analytics,
    get_period_comparison,
    get_trends_analytics,
)

COMMON_PARAMS = [
    OpenApiParameter(
        name="currency",
        type=OpenApiTypes.STR,
        enum=["UZS", "USD", "EUR", "RUB"],
        required=False,
    ),
    OpenApiParameter(
        name="period",
        type=OpenApiTypes.STR,
        enum=["daily", "weekly", "monthly", "yearly"],
        required=False,
    ),
    OpenApiParameter(name="date_from", type=OpenApiTypes.STR, required=False),
    OpenApiParameter(name="date_to", type=OpenApiTypes.STR, required=False),
    OpenApiParameter(name="tz", type=OpenApiTypes.STR, required=False),
]


class AnalyticsOverviewView(APIView):
    """Return currency-isolated financial summary for the selected period."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Analytics"],
        summary="Financial overview analytics",
        parameters=COMMON_PARAMS,
        responses={
            200: AnalyticsOverviewSerializer,
            400: OpenApiResponse(description="Invalid query parameters"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        data = get_overview_analytics(
            user=request.user,
            currency=request.query_params.get("currency"),
            period=request.query_params.get("period"),
            date_from=request.query_params.get("date_from"),
            date_to=request.query_params.get("date_to"),
            tz_name=request.query_params.get("tz"),
        )
        return Response(
            AnalyticsOverviewSerializer(data).data,
            status=status.HTTP_200_OK,
        )


class AnalyticsTrendsView(APIView):
    """Return chronological income, expense, and net cash flow trends."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Analytics"],
        summary="Income and expense trends",
        parameters=[
            *COMMON_PARAMS,
            OpenApiParameter(
                name="interval",
                type=OpenApiTypes.STR,
                enum=["daily", "weekly", "monthly"],
                required=False,
            ),
        ],
        responses={
            200: AnalyticsTrendsSerializer,
            400: OpenApiResponse(description="Invalid query parameters"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        data = get_trends_analytics(
            user=request.user,
            currency=request.query_params.get("currency"),
            interval=request.query_params.get("interval"),
            period=request.query_params.get("period"),
            date_from=request.query_params.get("date_from"),
            date_to=request.query_params.get("date_to"),
            tz_name=request.query_params.get("tz"),
        )
        return Response(
            AnalyticsTrendsSerializer(data).data,
            status=status.HTTP_200_OK,
        )


class AnalyticsCategoriesView(APIView):
    """Return category-level totals and percentages for a currency and type."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Analytics"],
        summary="Category analytics breakdown",
        parameters=[
            *COMMON_PARAMS,
            OpenApiParameter(
                name="category_type",
                type=OpenApiTypes.STR,
                enum=["INCOME", "EXPENSE"],
                required=False,
            ),
        ],
        responses={
            200: AnalyticsCategoryBreakdownSerializer,
            400: OpenApiResponse(description="Invalid query parameters"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        data = get_category_analytics(
            user=request.user,
            currency=request.query_params.get("currency"),
            category_type=request.query_params.get("category_type"),
            period=request.query_params.get("period"),
            date_from=request.query_params.get("date_from"),
            date_to=request.query_params.get("date_to"),
            tz_name=request.query_params.get("tz"),
        )
        return Response(
            AnalyticsCategoryBreakdownSerializer(data).data,
            status=status.HTTP_200_OK,
        )


class AnalyticsComparisonView(APIView):
    """Compare current period totals against the previous equivalent period."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Analytics"],
        summary="Period-over-period comparison",
        parameters=COMMON_PARAMS,
        responses={
            200: AnalyticsComparisonSerializer,
            400: OpenApiResponse(description="Invalid query parameters"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        data = get_period_comparison(
            user=request.user,
            currency=request.query_params.get("currency"),
            period=request.query_params.get("period"),
            date_from=request.query_params.get("date_from"),
            date_to=request.query_params.get("date_to"),
            tz_name=request.query_params.get("tz"),
        )
        return Response(
            AnalyticsComparisonSerializer(data).data,
            status=status.HTTP_200_OK,
        )
