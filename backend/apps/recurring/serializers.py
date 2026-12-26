"""Serializers for recurring transaction rules and execution history."""

from rest_framework import serializers

from apps.categories.models import Category
from apps.wallets.models import WalletCurrency

from .models import RecurringExecution, RecurringRule


class RecurringRuleSerializer(serializers.ModelSerializer):
    """Read serializer for recurring rules."""

    currency = serializers.CharField(source="wallet_currency.currency", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_system_key = serializers.CharField(
        source="category.system_key", read_only=True
    )
    category_icon = serializers.CharField(source="category.icon", read_only=True)
    category_color = serializers.CharField(source="category.color", read_only=True)

    class Meta:
        model = RecurringRule
        fields = (
            "id",
            "wallet_currency",
            "currency",
            "category",
            "category_name",
            "category_system_key",
            "category_icon",
            "category_color",
            "transaction_type",
            "income_classification",
            "amount",
            "description",
            "frequency",
            "interval",
            "weekday",
            "day_of_month",
            "start_date",
            "start_time",
            "timezone_name",
            "end_date",
            "next_run_at",
            "last_run_at",
            "status",
            "last_error_code",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class RecurringRuleCreateSerializer(serializers.Serializer):
    """Write serializer for creating a recurring rule."""

    wallet_currency = serializers.PrimaryKeyRelatedField(
        queryset=WalletCurrency.objects.select_related("wallet").all()
    )
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())
    transaction_type = serializers.ChoiceField(
        choices=RecurringRule.TransactionType.choices
    )
    income_classification = serializers.ChoiceField(
        choices=RecurringRule.IncomeClassification.choices,
        required=False,
        allow_null=True,
        default=None,
    )
    amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    description = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )
    frequency = serializers.ChoiceField(choices=RecurringRule.Frequency.choices)
    interval = serializers.IntegerField(min_value=1, default=1)
    weekday = serializers.IntegerField(
        min_value=0, max_value=6, required=False, allow_null=True, default=None
    )
    day_of_month = serializers.IntegerField(
        min_value=1, max_value=31, required=False, allow_null=True, default=None
    )
    start_date = serializers.DateField()
    start_time = serializers.TimeField()
    timezone_name = serializers.CharField(max_length=64, default="UTC")
    end_date = serializers.DateField(required=False, allow_null=True, default=None)


class RecurringRuleUpdateSerializer(serializers.Serializer):
    """Write serializer for updating an active or paused recurring rule."""

    wallet_currency = serializers.PrimaryKeyRelatedField(
        queryset=WalletCurrency.objects.select_related("wallet").all(),
        required=False,
    )
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), required=False
    )
    income_classification = serializers.ChoiceField(
        choices=RecurringRule.IncomeClassification.choices,
        required=False,
        allow_null=True,
    )
    amount = serializers.DecimalField(
        max_digits=20, decimal_places=4, required=False
    )
    description = serializers.CharField(
        max_length=500, required=False, allow_blank=True
    )
    frequency = serializers.ChoiceField(
        choices=RecurringRule.Frequency.choices, required=False
    )
    interval = serializers.IntegerField(min_value=1, required=False)
    weekday = serializers.IntegerField(
        min_value=0, max_value=6, required=False, allow_null=True
    )
    day_of_month = serializers.IntegerField(
        min_value=1, max_value=31, required=False, allow_null=True
    )
    start_date = serializers.DateField(required=False)
    start_time = serializers.TimeField(required=False)
    timezone_name = serializers.CharField(max_length=64, required=False)
    end_date = serializers.DateField(required=False, allow_null=True)


class RecurringExecutionSerializer(serializers.ModelSerializer):
    """Read serializer for recurring execution history entries."""

    class Meta:
        model = RecurringExecution
        fields = (
            "id",
            "recurring_rule",
            "scheduled_for",
            "transaction",
            "status",
            "error_code",
            "executed_at",
            "created_at",
        )
        read_only_fields = fields


class TemplateConfirmSerializer(serializers.Serializer):
    """Write serializer for manually confirming a saved template as a transaction."""

    amount = serializers.DecimalField(
        max_digits=20, decimal_places=4, required=False
    )
    description = serializers.CharField(
        max_length=500, required=False, allow_blank=True
    )
    transaction_date = serializers.DateTimeField(required=False)
