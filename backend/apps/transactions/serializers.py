"""Serializers for Transaction CRUD endpoints."""

from decimal import Decimal
from typing import Any
from rest_framework import serializers
from apps.categories.models import Category
from .models import Transaction

FORBIDDEN_TRANSACTION_FIELDS = {"user", "user_id", "id", "is_voided", "voided_at"}


class TransactionSerializer(serializers.ModelSerializer):
    """Read-only representation of a financial transaction."""

    currency = serializers.CharField(
        source="wallet_currency.currency", read_only=True
    )
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Transaction
        fields = (
            "id",
            "wallet_currency",
            "currency",
            "category",
            "category_name",
            "transaction_type",
            "income_classification",
            "amount",
            "description",
            "transaction_date",
            "is_voided",
            "voided_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class TransactionCreateSerializer(serializers.Serializer):
    """Input serializer for creating an income or expense transaction."""

    wallet_currency = serializers.UUIDField()
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())
    transaction_type = serializers.ChoiceField(
        choices=Transaction.TransactionType.choices
    )
    income_classification = serializers.ChoiceField(
        choices=Transaction.IncomeClassification.choices,
        required=False,
        allow_null=True,
    )
    amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    description = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        default="",
    )
    transaction_date = serializers.DateTimeField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_TRANSACTION_FIELDS.intersection(
            self.initial_data.keys()
        )
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be set by clients."
                    for field in sorted(attempted)
                }
            )
        return attrs


class TransactionUpdateSerializer(serializers.Serializer):
    """Input serializer for updating a non-voided transaction."""

    wallet_currency = serializers.UUIDField(required=False)
    category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        required=False,
    )
    transaction_type = serializers.ChoiceField(
        choices=Transaction.TransactionType.choices,
        required=False,
    )
    income_classification = serializers.ChoiceField(
        choices=Transaction.IncomeClassification.choices,
        required=False,
        allow_null=True,
    )
    amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
        required=False,
    )
    description = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
    )
    transaction_date = serializers.DateTimeField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_TRANSACTION_FIELDS.intersection(
            self.initial_data.keys()
        )
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified through this endpoint."
                    for field in sorted(attempted)
                }
            )
        if not attrs:
            raise serializers.ValidationError(
                "At least one updatable field must be provided."
            )
        return attrs
