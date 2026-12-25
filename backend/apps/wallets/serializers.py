"""Serializers for Wallet and WalletCurrency endpoints."""

from decimal import Decimal
from typing import Any
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from apps.transactions.services import calculate_currency_balance
from .models import Wallet, WalletCurrency


class WalletCurrencySerializer(serializers.ModelSerializer):
    """Read-only representation of a currency balance entry."""

    current_balance = serializers.SerializerMethodField()
    opening_balance_editable = serializers.SerializerMethodField()

    class Meta:
        model = WalletCurrency
        fields = (
            "id",
            "currency",
            "opening_balance",
            "current_balance",
            "opening_balance_editable",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.DECIMAL)
    def get_current_balance(self, obj: WalletCurrency) -> str:
        balance = getattr(obj, "annotated_current_balance", None)
        if balance is None:
            balance = calculate_currency_balance(obj)
        return f"{Decimal(balance):.4f}"

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_opening_balance_editable(self, obj: WalletCurrency) -> bool:
        editable = getattr(obj, "annotated_opening_balance_editable", None)
        if editable is not None:
            return bool(editable)
        return not obj.transactions.exists()


class WalletSerializer(serializers.ModelSerializer):
    """Read-only representation of the user's main wallet and its currencies."""

    currencies = WalletCurrencySerializer(many=True, read_only=True)

    class Meta:
        model = Wallet
        fields = (
            "id",
            "name",
            "currencies",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class WalletUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating the wallet name only."""

    class Meta:
        model = Wallet
        fields = ("name",)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        for forbidden in ("user", "user_id", "id"):
            if forbidden in self.initial_data:
                raise serializers.ValidationError(
                    {forbidden: "This field cannot be modified."}
                )
        return attrs

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Wallet name cannot be empty.")
        return cleaned


class WalletCurrencyCreateSerializer(serializers.Serializer):
    """Serializer for adding a supported currency to the user's wallet."""

    currency = serializers.ChoiceField(choices=WalletCurrency.Currency.choices)
    opening_balance = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0000"),
        default=Decimal("0.0000"),
        required=False,
    )


class WalletCurrencyUpdateSerializer(serializers.Serializer):
    """Serializer for updating opening_balance or is_active on a currency entry."""

    opening_balance = serializers.DecimalField(
        max_digits=20,
        decimal_places=4,
        min_value=Decimal("0.0000"),
        required=False,
    )
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        for forbidden in ("currency", "wallet", "wallet_id", "id"):
            if forbidden in self.initial_data:
                raise serializers.ValidationError(
                    {forbidden: "This field cannot be modified."}
                )
        if not attrs:
            raise serializers.ValidationError(
                "At least one of opening_balance or is_active must be provided."
            )
        return attrs
