"""Serializers for authentication and user profile endpoints."""

from typing import Any
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken
from apps.wallets.services import ensure_wallet_for_user
from .models import User

PRIVILEGED_REGISTRATION_FIELDS = {"is_staff", "is_superuser", "is_active"}
PROTECTED_PROFILE_FIELDS = {
    "email",
    "password",
    "is_staff",
    "is_superuser",
    "is_active",
}


class UserSerializer(serializers.ModelSerializer):
    """Safe user representation without sensitive fields."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "preferred_language",
            "preferred_currency",
            "theme",
            "is_email_verified",
            "date_joined",
        )
        read_only_fields = fields


class RegisterResponseSerializer(serializers.Serializer):
    """OpenAPI schema serializer for registration response (no JWT until verified)."""

    user = UserSerializer()
    detail = serializers.CharField()
    email_verification_required = serializers.BooleanField()


class AuthTokensSerializer(serializers.Serializer):
    """OpenAPI schema serializer for JWT tokens (refresh omitted for browser clients)."""

    access = serializers.CharField()
    refresh = serializers.CharField(required=False)


class AuthResponseSerializer(serializers.Serializer):
    """OpenAPI schema serializer for registration and login responses."""

    user = UserSerializer()
    tokens = AuthTokensSerializer()


class DetailResponseSerializer(serializers.Serializer):
    """OpenAPI schema serializer for simple status/error responses."""

    detail = serializers.CharField()


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for new user registration."""

    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    password_confirm = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )
    preferred_language = serializers.ChoiceField(
        choices=User.Language.choices,
        default=User.Language.UZBEK,
        required=False,
    )
    preferred_currency = serializers.ChoiceField(
        choices=User.Currency.choices,
        default=User.Currency.UZS,
        required=False,
    )
    theme = serializers.ChoiceField(
        choices=User.Theme.choices,
        default=User.Theme.LIGHT,
        required=False,
    )

    class Meta:
        model = User
        fields = (
            "email",
            "password",
            "password_confirm",
            "first_name",
            "last_name",
            "preferred_language",
            "preferred_currency",
            "theme",
        )

    def validate_email(self, value: str) -> str:
        cleaned = value.strip()
        normalized = User.objects.normalize_email(cleaned)
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError(
                "A user with this email address already exists."
            )
        return normalized

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted_privileged = PRIVILEGED_REGISTRATION_FIELDS.intersection(
            self.initial_data.keys()
        )
        if attempted_privileged:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be set during registration."
                    for field in sorted(attempted_privileged)
                }
            )

        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )

        candidate = User(
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        validate_password(attrs["password"], user=candidate)
        return attrs

    def create(self, validated_data: dict[str, Any]) -> User:
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        with transaction.atomic():
            user = User.objects.create_user(
                password=password,
                is_email_verified=False,
                email_verified_at=None,
                **validated_data,
            )
            ensure_wallet_for_user(user)
        return user


class LoginSerializer(serializers.Serializer):
    """Serializer for email and password authentication."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        email = attrs["email"].strip()
        password = attrs["password"]

        user = User.objects.filter(email__iexact=email).first()
        if user is None or not user.check_password(password) or not user.is_active:
            raise AuthenticationFailed("Invalid email or password.")

        if not user.is_email_verified:
            raise AuthenticationFailed(
                "Please verify your email address before signing in.",
                code="email_not_verified",
            )

        attrs["user"] = user
        return attrs


class LogoutSerializer(serializers.Serializer):
    """Serializer for refresh token blacklisting on logout."""

    refresh = serializers.CharField(required=False, allow_blank=True)

    def validate_refresh(self, value: str) -> str:
        return value.strip() if value else ""


class UserProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating mutable user profile preferences."""

    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "preferred_language",
            "preferred_currency",
            "theme",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        attempted_protected = PROTECTED_PROFILE_FIELDS.intersection(
            self.initial_data.keys()
        )
        if attempted_protected:
            raise serializers.ValidationError(
                {
                    field: "This field cannot be modified through this endpoint."
                    for field in sorted(attempted_protected)
                }
            )
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for authenticated password change."""

    current_password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )
    new_password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )
    new_password_confirm = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )

    def validate_current_password(self, value: str) -> str:
        user: User = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "New passwords do not match."}
            )
        validate_password(attrs["new_password"], user=self.context["request"].user)
        return attrs


def build_tokens_for_user(user: User) -> dict[str, str]:
    """Generate a fresh JWT access and refresh token pair for a user."""
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


class TokenOnlySerializer(serializers.Serializer):
    """Serializer for single-use email action token confirmation."""

    token = serializers.CharField(write_only=True, trim_whitespace=True)


class EmailOnlySerializer(serializers.Serializer):
    """Serializer accepting an email address for verification/reset requests."""

    email = serializers.EmailField()

    def validate_email(self, value: str) -> str:
        return User.objects.normalize_email(value.strip())


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Serializer for completing password recovery using a single-use token."""

    token = serializers.CharField(write_only=True, trim_whitespace=True)
    new_password = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )
    new_password_confirm = serializers.CharField(
        write_only=True, style={"input_type": "password"}
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "New passwords do not match."}
            )
        validate_password(attrs["new_password"])
        return attrs


class EmailChangeRequestSerializer(serializers.Serializer):
    """Serializer for requesting a verified email address change."""

    new_email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_password(self, value: str) -> str:
        user: User = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_email(self, value: str) -> str:
        user: User = self.context["request"].user
        normalized = User.objects.normalize_email(value.strip())
        if normalized.lower() == user.email.lower():
            raise serializers.ValidationError(
                "New email address must be different from your current email."
            )
        if User.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError(
                "A user with this email address already exists."
            )
        return normalized
