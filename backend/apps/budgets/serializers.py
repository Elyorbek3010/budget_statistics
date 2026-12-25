"""Serializers for Budget CRUD endpoints."""

from decimal import Decimal
from typing import Any
from rest_framework import serializers
from apps.categories.models import Category

FORBIDDEN_BUDGET_FIELDS = {"user", "user_id", "id", "period_start"}


class BudgetProgressSerializer(serializers.Serializer):
    """Read-only representation of a monthly budget with spending progress."""

    id = serializers.UUIDField()
    wallet_currency = serializers.UUIDField()
    currency = serializers.CharField()
    category = serializers.UUIDField()
    category_name = serializers.CharField()
    category_system_key = serializers.CharField(allow_null=True)
    category_icon = serializers.CharField()
    category_color = serializers.CharField()
    month = serializers.CharField()
    period_start = serializers.DateField()
    budget_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    spent_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    remaining_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    percentage_used = serializers.DecimalField(max_digits=7, decimal_places=2)
    status = serializers.ChoiceField(choices=["NORMAL", "WARNING", "EXCEEDED"])
    is_active = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class BudgetCreateSerializer(serializers.Serializer):
    """Input serializer for creating a monthly category budget."""

    wallet_currency = serializers.UUIDField()
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())
    amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    month = serializers.CharField(max_length=7)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_BUDGET_FIELDS.intersection(self.initial_data.keys())
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be set by clients."
                    for field in sorted(attempted)
                }
            )
        return attrs


class BudgetUpdateSerializer(serializers.Serializer):
    """Input serializer for updating budget amount or active status."""

    amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
        required=False,
    )
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        forbidden = {
            "user",
            "user_id",
            "id",
            "wallet_currency",
            "category",
            "period_start",
            "month",
        }
        attempted = forbidden.intersection(self.initial_data.keys())
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified."
                    for field in sorted(attempted)
                }
            )
        if not attrs:
            raise serializers.ValidationError(
                "At least one of amount or is_active must be provided."
            )
        return attrs
