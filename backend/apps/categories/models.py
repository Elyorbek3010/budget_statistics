"""Category models for system and user-defined income/expense categories."""

import uuid
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower


HEX_COLOR_VALIDATOR = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="Color must be a valid 6-digit hexadecimal code (e.g. #2563EB).",
)


class Category(models.Model):
    """System or custom income/expense category."""

    class CategoryType(models.TextChoices):
        INCOME = "INCOME", "Income"
        EXPENSE = "EXPENSE", "Expense"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="categories",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=100)
    category_type = models.CharField(
        max_length=10,
        choices=CategoryType.choices,
    )
    icon = models.CharField(max_length=50, default="tag")
    color = models.CharField(
        max_length=7,
        default="#64748B",
        validators=[HEX_COLOR_VALIDATOR],
    )
    system_key = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "category"
        verbose_name_plural = "categories"
        ordering = ["category_type", "name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                "user",
                "category_type",
                condition=models.Q(user__isnull=False),
                name="unique_custom_category_name_ci",
            ),
            models.UniqueConstraint(
                Lower("name"),
                "category_type",
                condition=models.Q(user__isnull=True),
                name="unique_system_category_name_ci",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(user__isnull=True, system_key__isnull=False)
                    | models.Q(user__isnull=False, system_key__isnull=True)
                ),
                name="category_system_key_matches_ownership",
            ),
        ]
        indexes = [
            models.Index(
                fields=["user", "category_type", "is_active"],
                name="cat_user_type_active_idx",
            ),
            models.Index(
                fields=["category_type", "is_active"],
                name="cat_type_active_idx",
            ),
        ]

    @property
    def is_system(self) -> bool:
        """Return True if this is a shared system category."""
        return self.user_id is None

    def __str__(self) -> str:
        scope = "System" if self.is_system else self.user.email
        return f"{self.name} [{self.category_type}] ({scope})"
