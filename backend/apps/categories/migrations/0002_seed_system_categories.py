"""Seed default shared system categories for INCOME and EXPENSE."""

from django.db import migrations

DEFAULT_SYSTEM_CATEGORIES = [
    # INCOME (6)
    {
        "system_key": "income_salary",
        "name": "Salary",
        "category_type": "INCOME",
        "icon": "banknote",
        "color": "#16A34A",
    },
    {
        "system_key": "income_freelance",
        "name": "Freelance",
        "category_type": "INCOME",
        "icon": "laptop",
        "color": "#0EA5E9",
    },
    {
        "system_key": "income_business",
        "name": "Business",
        "category_type": "INCOME",
        "icon": "briefcase",
        "color": "#2563EB",
    },
    {
        "system_key": "income_investments",
        "name": "Investments",
        "category_type": "INCOME",
        "icon": "trending-up",
        "color": "#7C3AED",
    },
    {
        "system_key": "income_gifts",
        "name": "Gifts",
        "category_type": "INCOME",
        "icon": "gift",
        "color": "#EC4899",
    },
    {
        "system_key": "income_other",
        "name": "Other income",
        "category_type": "INCOME",
        "icon": "plus-circle",
        "color": "#14B8A6",
    },
    # EXPENSE (12)
    {
        "system_key": "expense_food",
        "name": "Food and groceries",
        "category_type": "EXPENSE",
        "icon": "utensils",
        "color": "#F97316",
    },
    {
        "system_key": "expense_transport",
        "name": "Transportation",
        "category_type": "EXPENSE",
        "icon": "car",
        "color": "#3B82F6",
    },
    {
        "system_key": "expense_housing",
        "name": "Housing and rent",
        "category_type": "EXPENSE",
        "icon": "home",
        "color": "#6366F1",
    },
    {
        "system_key": "expense_utilities",
        "name": "Utilities",
        "category_type": "EXPENSE",
        "icon": "zap",
        "color": "#EAB308",
    },
    {
        "system_key": "expense_healthcare",
        "name": "Healthcare",
        "category_type": "EXPENSE",
        "icon": "heart-pulse",
        "color": "#EF4444",
    },
    {
        "system_key": "expense_shopping",
        "name": "Shopping",
        "category_type": "EXPENSE",
        "icon": "shopping-bag",
        "color": "#EC4899",
    },
    {
        "system_key": "expense_education",
        "name": "Education",
        "category_type": "EXPENSE",
        "icon": "graduation-cap",
        "color": "#8B5CF6",
    },
    {
        "system_key": "expense_entertainment",
        "name": "Entertainment",
        "category_type": "EXPENSE",
        "icon": "film",
        "color": "#D946EF",
    },
    {
        "system_key": "expense_travel",
        "name": "Travel",
        "category_type": "EXPENSE",
        "icon": "plane",
        "color": "#06B6D4",
    },
    {
        "system_key": "expense_family",
        "name": "Family",
        "category_type": "EXPENSE",
        "icon": "users",
        "color": "#10B981",
    },
    {
        "system_key": "expense_subscriptions",
        "name": "Subscriptions",
        "category_type": "EXPENSE",
        "icon": "repeat",
        "color": "#64748B",
    },
    {
        "system_key": "expense_other",
        "name": "Other expenses",
        "category_type": "EXPENSE",
        "icon": "more-horizontal",
        "color": "#475569",
    },
]


def seed_system_categories(apps, _schema_editor) -> None:
    Category = apps.get_model("categories", "Category")
    for item in DEFAULT_SYSTEM_CATEGORIES:
        Category.objects.get_or_create(
            system_key=item["system_key"],
            defaults={
                "user": None,
                "name": item["name"],
                "category_type": item["category_type"],
                "icon": item["icon"],
                "color": item["color"],
                "is_active": True,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("categories", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_system_categories, migrations.RunPython.noop),
    ]
