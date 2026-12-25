"""Custom User model using email as the unique login identifier."""

import uuid
from typing import Any
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager["User"]):
    """Custom manager for email-based User model."""

    def create_user(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        if not email or not email.strip():
            raise ValueError("The Email field must be set.")
        normalized_email = self.normalize_email(email.strip())
        user = self.model(email=normalized_email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_email_verified", True)
        if extra_fields.get("is_email_verified") and "email_verified_at" not in extra_fields:
            extra_fields["email_verified_at"] = timezone.now()

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Custom User model for SALARYFLOW."""

    class Language(models.TextChoices):
        UZBEK = "uz", "Uzbek"
        RUSSIAN = "ru", "Russian"
        ENGLISH = "en", "English"

    class Currency(models.TextChoices):
        UZS = "UZS", "Uzbekistani Som"
        USD = "USD", "US Dollar"
        EUR = "EUR", "Euro"
        RUB = "RUB", "Russian Ruble"

    class Theme(models.TextChoices):
        LIGHT = "light", "Light"
        DARK = "dark", "Dark"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=255)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    preferred_language = models.CharField(
        max_length=5,
        choices=Language.choices,
        default=Language.ENGLISH,
    )
    preferred_currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.UZS,
    )
    theme = models.CharField(
        max_length=10,
        choices=Theme.choices,
        default=Theme.LIGHT,
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return self.email


class EmailActionToken(models.Model):
    """Hashed, single-use, expiring token for email verification and recovery."""

    class Purpose(models.TextChoices):
        VERIFY_EMAIL = "VERIFY_EMAIL", "Verify Email"
        RESET_PASSWORD = "RESET_PASSWORD", "Reset Password"
        CHANGE_EMAIL = "CHANGE_EMAIL", "Change Email"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_tokens",
    )
    purpose = models.CharField(max_length=24, choices=Purpose.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    target_email = models.EmailField(max_length=255, blank=True, default="")
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "email action token"
        verbose_name_plural = "email action tokens"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "purpose", "used_at"],
                name="email_tok_usr_purp_used_idx",
            ),
            models.Index(fields=["expires_at"], name="email_tok_exp_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.purpose} ({self.user_id})"
