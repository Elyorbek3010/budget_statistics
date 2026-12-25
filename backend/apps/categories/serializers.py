"""Serializers for Category listing, creation, update, and soft-deletion."""

from typing import Any
from django.db import IntegrityError
from rest_framework import serializers
from .models import Category, HEX_COLOR_VALIDATOR

FORBIDDEN_CLIENT_FIELDS = {"user", "user_id", "system_key", "is_system", "id"}


class CategorySerializer(serializers.ModelSerializer):
    """Read-only representation of a system or custom category."""

    is_system = serializers.BooleanField(read_only=True)

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "category_type",
            "icon",
            "color",
            "system_key",
            "is_system",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class CategoryCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating a user-owned custom category."""

    color = serializers.CharField(
        max_length=7,
        default="#64748B",
        required=False,
        validators=[HEX_COLOR_VALIDATOR],
    )
    icon = serializers.CharField(max_length=50, default="tag", required=False)

    class Meta:
        model = Category
        fields = ("name", "category_type", "icon", "color")

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Category name cannot be empty.")
        return cleaned

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_CLIENT_FIELDS.intersection(self.initial_data.keys())
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be set by clients."
                    for field in sorted(attempted)
                }
            )

        user = self.context["request"].user
        name = attrs["name"]
        category_type = attrs["category_type"]
        if Category.objects.filter(
            user=user,
            category_type=category_type,
            name__iexact=name,
        ).exists():
            raise serializers.ValidationError(
                {
                    "name": "A custom category with this name already exists for this type."
                }
            )
        return attrs

    def create(self, validated_data: dict[str, Any]) -> Category:
        user = self.context["request"].user
        try:
            return Category.objects.create(user=user, system_key=None, **validated_data)
        except IntegrityError as exc:
            raise serializers.ValidationError(
                {
                    "name": "A custom category with this name already exists for this type."
                }
            ) from exc


class CategoryUpdateSerializer(serializers.ModelSerializer):
    """Serializer for editing a user-owned custom category."""

    color = serializers.CharField(
        max_length=7,
        required=False,
        validators=[HEX_COLOR_VALIDATOR],
    )

    class Meta:
        model = Category
        fields = ("name", "icon", "color", "is_active")

    def validate_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Category name cannot be empty.")
        return cleaned

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted = FORBIDDEN_CLIENT_FIELDS.intersection(self.initial_data.keys())
        if attempted:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified."
                    for field in sorted(attempted)
                }
            )

        if "name" in attrs and self.instance is not None:
            duplicate = (
                Category.objects.filter(
                    user=self.instance.user,
                    category_type=self.instance.category_type,
                    name__iexact=attrs["name"],
                )
                .exclude(id=self.instance.id)
                .exists()
            )
            if duplicate:
                raise serializers.ValidationError(
                    {
                        "name": "A custom category with this name already exists for this type."
                    }
                )
        return attrs
