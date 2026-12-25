"""OpenAPI response serializers for financial analytics endpoints."""

from rest_framework import serializers


class AnalyticsOverviewSerializer(serializers.Serializer):
    """Schema for GET /api/v1/analytics/overview/."""

    currency = serializers.CharField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    total_income = serializers.DecimalField(max_digits=20, decimal_places=4)
    total_expenses = serializers.DecimalField(max_digits=20, decimal_places=4)
    net_cash_flow = serializers.DecimalField(max_digits=20, decimal_places=4)
    transaction_count = serializers.IntegerField()
    income_transaction_count = serializers.IntegerField()
    expense_transaction_count = serializers.IntegerField()
    savings_rate = serializers.DecimalField(max_digits=7, decimal_places=2)


class TrendPointSerializer(serializers.Serializer):
    """Schema for a single chronological trend data point."""

    period_label = serializers.CharField()
    date = serializers.DateField()
    income = serializers.DecimalField(max_digits=20, decimal_places=4)
    expenses = serializers.DecimalField(max_digits=20, decimal_places=4)
    net_cash_flow = serializers.DecimalField(max_digits=20, decimal_places=4)


class AnalyticsTrendsSerializer(serializers.Serializer):
    """Schema for GET /api/v1/analytics/trends/."""

    currency = serializers.CharField()
    interval = serializers.CharField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    points = TrendPointSerializer(many=True)


class CategoryBreakdownItemSerializer(serializers.Serializer):
    """Schema for a single category breakdown item."""

    category_id = serializers.UUIDField()
    category_name = serializers.CharField()
    system_key = serializers.CharField(allow_null=True)
    icon = serializers.CharField()
    color = serializers.CharField()
    total_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    transaction_count = serializers.IntegerField()
    percentage = serializers.DecimalField(max_digits=6, decimal_places=2)


class AnalyticsCategoryBreakdownSerializer(serializers.Serializer):
    """Schema for GET /api/v1/analytics/categories/."""

    currency = serializers.CharField()
    category_type = serializers.CharField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    total_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    categories = CategoryBreakdownItemSerializer(many=True)


class AnalyticsComparisonSerializer(serializers.Serializer):
    """Schema for GET /api/v1/analytics/comparison/."""

    currency = serializers.CharField()
    current_period_start = serializers.DateTimeField()
    current_period_end = serializers.DateTimeField()
    previous_period_start = serializers.DateTimeField()
    previous_period_end = serializers.DateTimeField()
    current_income = serializers.DecimalField(max_digits=20, decimal_places=4)
    previous_income = serializers.DecimalField(max_digits=20, decimal_places=4)
    current_expenses = serializers.DecimalField(max_digits=20, decimal_places=4)
    previous_expenses = serializers.DecimalField(max_digits=20, decimal_places=4)
    income_percentage_change = serializers.DecimalField(
        max_digits=9, decimal_places=2, allow_null=True
    )
    expense_percentage_change = serializers.DecimalField(
        max_digits=9, decimal_places=2, allow_null=True
    )
    current_net_cash_flow = serializers.DecimalField(
        max_digits=20, decimal_places=4
    )
    previous_net_cash_flow = serializers.DecimalField(
        max_digits=20, decimal_places=4
    )
