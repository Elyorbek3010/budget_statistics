from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import EmailActionToken, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for the custom email-based User model."""

    ordering = ("-date_joined",)
    list_display = (
        "email",
        "first_name",
        "last_name",
        "preferred_language",
        "preferred_currency",
        "is_email_verified",
        "is_staff",
        "is_active",
    )
    list_filter = (
        "is_email_verified",
        "is_staff",
        "is_superuser",
        "is_active",
        "preferred_language",
        "preferred_currency",
        "theme",
    )
    search_fields = ("email", "first_name", "last_name")
    readonly_fields = (
        "id",
        "email_verified_at",
        "date_joined",
        "updated_at",
        "last_login",
    )
    fieldsets = (
        (None, {"fields": ("id", "email", "password")}),
        (
            "Personal info",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "preferred_language",
                    "preferred_currency",
                    "theme",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_email_verified",
                    "email_verified_at",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (
            "Important dates",
            {"fields": ("last_login", "date_joined", "updated_at")},
        ),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "first_name",
                    "last_name",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(EmailActionToken)
class EmailActionTokenAdmin(admin.ModelAdmin):
    """Read-only audit view for hashed email action tokens."""

    list_display = ("id", "user", "purpose", "target_email", "expires_at", "used_at", "created_at")
    list_filter = ("purpose",)
    search_fields = ("user__email", "target_email")
    readonly_fields = ("id", "user", "purpose", "token_hash", "target_email", "expires_at", "used_at", "created_at")

    def has_add_permission(self, request):
        return False
