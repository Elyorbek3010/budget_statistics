"""Django admin configuration for Category."""

from django.contrib import admin
from django.http import HttpRequest
from .models import Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Admin configuration protecting shared system categories from edits."""

    list_display = (
        "name",
        "category_type",
        "ownership_display",
        "is_system_display",
        "icon",
        "color",
        "is_active",
        "created_at",
    )
    list_filter = (
        "category_type",
        "is_active",
        ("user", admin.EmptyFieldListFilter),
    )
    search_fields = ("name", "system_key", "user__email")
    readonly_fields = ("id", "system_key", "created_at", "updated_at")
    list_select_related = ("user",)

    @admin.display(description="Owner")
    def ownership_display(self, obj: Category) -> str:
        return "System" if obj.is_system else obj.user.email

    @admin.display(boolean=True, description="System")
    def is_system_display(self, obj: Category) -> bool:
        return obj.is_system

    def has_change_permission(
        self, request: HttpRequest, obj: Category | None = None
    ) -> bool:
        if obj is not None and obj.is_system:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(
        self, request: HttpRequest, obj: Category | None = None
    ) -> bool:
        if obj is not None and obj.is_system:
            return False
        return super().has_delete_permission(request, obj)
