"""Serializers for SavingsGoal and SavingsGoalEntry endpoints."""

from decimal import Decimal
from typing import Any
from rest_framework import serializers
from .models import SavingsGoalEntry

FORBIDDEN_GOAL_FIELDS = {"user", "user_id", "id"}
FORBIDDEN_GOAL_UPDATE_FIELDS = {
    "user",
    "user_id",
    "id",
    "wallet_currency",
    "currency",
}


class SavingsGoalProgressSerializer(serializers.Serializer):
    """Read-only representation of a savings goal with derived progress."""

    id = serializers.UUIDField()
    wallet_currency = serializers.UUIDField()
    currency = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField()
    target_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    saved_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    remaining_amount = serializers.DecimalField(max_digits=20, decimal_places=4)
    progress_percentage = serializers.DecimalField(max_digits=7, decimal_places=2)
    target_date = serializers.DateField(allow_null=True)
    is_archived = serializers.BooleanField()
    status = serializers.ChoiceField(
        choices=["ACTIVE", "COMPLETED", "ARCHIVED"]
    )
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class SavingsGoalCreateSerializer(serializers.Serializer):
    """Input serializer for creating a savings goal."""

    wallet_currency = serializers.UUIDField()
    name = serializers.CharField(max_length=150)
    description = serializers.CharField(
        required=False, allow_blank=True, default=""
    )
    target_amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    target_date = serializers.DateField(required=False, allow_null=True)

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Goal name cannot be empty.")
        return cleaned

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_GOAL_FIELDS.intersection(self.initial_data.keys())
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be set by clients."
                    for field in sorted(attempted)
                }
            )
        return attrs


class SavingsGoalUpdateSerializer(serializers.Serializer):
    """Input serializer for updating a savings goal (currency is immutable)."""

    name = serializers.CharField(max_length=150, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    target_amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
        required=False,
    )
    target_date = serializers.DateField(required=False, allow_null=True)
    is_archived = serializers.BooleanField(required=False)

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Goal name cannot be empty.")
        return cleaned

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_GOAL_UPDATE_FIELDS.intersection(
            self.initial_data.keys()
        )
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified."
                    for field in sorted(attempted)
                }
            )
        if not attrs:
            raise serializers.ValidationError(
                "At least one updatable field must be provided."
            )
        return attrs


class SavingsGoalEntrySerializer(serializers.ModelSerializer):
    """Read-only representation of a savings goal contribution or withdrawal."""

    class Meta:
        model = SavingsGoalEntry
        fields = (
            "id",
            "savings_goal",
            "entry_type",
            "amount",
            "entry_date",
            "description",
            "is_voided",
            "voided_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class SavingsGoalEntryCreateSerializer(serializers.Serializer):
    """Input serializer for recording a contribution or withdrawal."""

    entry_type = serializers.ChoiceField(
        choices=SavingsGoalEntry.EntryType.choices
    )
    amount = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0001"),
    )
    entry_date = serializers.DateField()
    description = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )
