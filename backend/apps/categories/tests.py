"""Tests for Category models, system seeding migration, admin, and REST API."""

import importlib
import uuid
from django.apps import apps as django_apps
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from apps.categories.admin import CategoryAdmin
from apps.categories.models import Category
from apps.users.models import User


class CategoryModelAndSeedTests(TestCase):
    """Tests for Category model constraints, validation, admin, and seeding."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="cat1@example.com",
            password="StrongPassword123!",
        )
        self.user2 = User.objects.create_user(
            email="cat2@example.com",
            password="StrongPassword123!",
        )

    def test_seeded_system_categories_exist_and_are_non_duplicating(self) -> None:
        self.assertEqual(Category.objects.filter(user__isnull=True).count(), 18)
        self.assertEqual(
            Category.objects.filter(
                user__isnull=True, category_type=Category.CategoryType.INCOME
            ).count(),
            6,
        )
        self.assertEqual(
            Category.objects.filter(
                user__isnull=True, category_type=Category.CategoryType.EXPENSE
            ).count(),
            12,
        )

        migration_module = importlib.import_module(
            "apps.categories.migrations.0002_seed_system_categories"
        )
        migration_module.seed_system_categories(django_apps, None)
        self.assertEqual(Category.objects.filter(user__isnull=True).count(), 18)

    def test_system_and_custom_category_creation_with_uuid(self) -> None:
        sys_cat = Category.objects.create(
            user=None,
            name="Bonus",
            category_type=Category.CategoryType.INCOME,
            icon="award",
            color="#22C55E",
            system_key="income_bonus_test",
        )
        self.assertIsInstance(sys_cat.id, uuid.UUID)
        self.assertTrue(sys_cat.is_system)

        custom_cat = Category.objects.create(
            user=self.user1,
            name="Coffee",
            category_type=Category.CategoryType.EXPENSE,
            icon="coffee",
            color="#92400E",
        )
        self.assertIsInstance(custom_cat.id, uuid.UUID)
        self.assertFalse(custom_cat.is_system)

    def test_case_insensitive_duplicate_custom_category_rejected(self) -> None:
        Category.objects.create(
            user=self.user1,
            name="Groceries Extra",
            category_type=Category.CategoryType.EXPENSE,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(
                    user=self.user1,
                    name="groceries extra",
                    category_type=Category.CategoryType.EXPENSE,
                )

        # Same name for a different type or different user is allowed
        same_name_income = Category.objects.create(
            user=self.user1,
            name="Groceries Extra",
            category_type=Category.CategoryType.INCOME,
        )
        same_name_other_user = Category.objects.create(
            user=self.user2,
            name="Groceries Extra",
            category_type=Category.CategoryType.EXPENSE,
        )
        self.assertIsNotNone(same_name_income.id)
        self.assertIsNotNone(same_name_other_user.id)

    def test_invalid_hex_color_rejected(self) -> None:
        cat = Category(
            user=self.user1,
            name="Invalid Color",
            category_type=Category.CategoryType.EXPENSE,
            color="not-a-color",
        )
        with self.assertRaises(DjangoValidationError):
            cat.full_clean()

    def test_admin_protects_system_categories(self) -> None:
        admin_instance = CategoryAdmin(Category, AdminSite())
        request = RequestFactory().get("/admin/")
        request.user = User.objects.create_superuser(
            email="admincat@example.com",
            password="AdminPassword123!",
        )
        sys_cat = Category.objects.filter(user__isnull=True).first()
        custom_cat = Category.objects.create(
            user=self.user1,
            name="Editable",
            category_type=Category.CategoryType.EXPENSE,
        )

        self.assertFalse(admin_instance.has_change_permission(request, sys_cat))
        self.assertFalse(admin_instance.has_delete_permission(request, sys_cat))
        self.assertTrue(admin_instance.has_change_permission(request, custom_cat))
        self.assertTrue(admin_instance.has_delete_permission(request, custom_cat))


class CategoryAPITests(APITestCase):
    """Tests for Category REST API endpoints and security isolation."""

    def setUp(self) -> None:
        self.user1 = User.objects.create_user(
            email="api1@example.com",
            password="StrongPassword123!",
        )
        self.user2 = User.objects.create_user(
            email="api2@example.com",
            password="StrongPassword123!",
        )
        self.list_create_url = reverse("categories:category-list-create")

    def test_unauthenticated_access_rejected(self) -> None:
        self.assertEqual(
            self.client.get(self.list_create_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post(
                self.list_create_url,
                {"name": "Test", "category_type": "EXPENSE"},
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_list_categories_and_filters(self) -> None:
        Category.objects.create(
            user=self.user1,
            name="Side Hustle",
            category_type=Category.CategoryType.INCOME,
        )
        Category.objects.create(
            user=self.user1,
            name="Old Expense",
            category_type=Category.CategoryType.EXPENSE,
            is_active=False,
        )
        Category.objects.create(
            user=self.user2,
            name="User2 Secret",
            category_type=Category.CategoryType.EXPENSE,
        )

        self.client.force_authenticate(user=self.user1)

        all_res = self.client.get(self.list_create_url)
        self.assertEqual(all_res.status_code, status.HTTP_200_OK)
        names = {item["name"] for item in all_res.data}
        self.assertIn("Salary", names)
        self.assertIn("Side Hustle", names)
        self.assertNotIn("User2 Secret", names)

        income_res = self.client.get(
            f"{self.list_create_url}?category_type=INCOME"
        )
        self.assertEqual(income_res.status_code, status.HTTP_200_OK)
        self.assertTrue(
            all(item["category_type"] == "INCOME" for item in income_res.data)
        )

        inactive_res = self.client.get(f"{self.list_create_url}?is_active=false")
        self.assertEqual(inactive_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(inactive_res.data), 1)
        self.assertEqual(inactive_res.data[0]["name"], "Old Expense")

    def test_create_custom_category_validations_and_rejections(self) -> None:
        self.client.force_authenticate(user=self.user1)

        created = self.client.post(
            self.list_create_url,
            {
                "name": "Gym Membership",
                "category_type": "EXPENSE",
                "icon": "dumbbell",
                "color": "#10B981",
            },
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertFalse(created.data["is_system"])
        self.assertIsNone(created.data["system_key"])

        dup_ci = self.client.post(
            self.list_create_url,
            {
                "name": "gym membership",
                "category_type": "EXPENSE",
            },
            format="json",
        )
        self.assertEqual(dup_ci.status_code, status.HTTP_400_BAD_REQUEST)

        bad_color = self.client.post(
            self.list_create_url,
            {
                "name": "Bad Color",
                "category_type": "EXPENSE",
                "color": "red",
            },
            format="json",
        )
        self.assertEqual(bad_color.status_code, status.HTTP_400_BAD_REQUEST)

        spoof_system = self.client.post(
            self.list_create_url,
            {
                "name": "Fake System",
                "category_type": "EXPENSE",
                "system_key": "fake_sys",
            },
            format="json",
        )
        self.assertEqual(spoof_system.status_code, status.HTTP_400_BAD_REQUEST)

        spoof_user = self.client.post(
            self.list_create_url,
            {
                "name": "Fake User",
                "category_type": "EXPENSE",
                "user": str(self.user2.id),
            },
            format="json",
        )
        self.assertEqual(spoof_user.status_code, status.HTTP_400_BAD_REQUEST)

    def test_edit_soft_delete_and_system_and_ownership_protection(self) -> None:
        custom_cat = Category.objects.create(
            user=self.user1,
            name="Hobbies",
            category_type=Category.CategoryType.EXPENSE,
            color="#3B82F6",
        )
        sys_cat = Category.objects.filter(user__isnull=True).first()

        custom_url = reverse(
            "categories:category-detail", kwargs={"category_id": str(custom_cat.id)}
        )
        sys_url = reverse(
            "categories:category-detail", kwargs={"category_id": str(sys_cat.id)}
        )

        # User 2 cannot read, edit, or delete User 1's custom category
        self.client.force_authenticate(user=self.user2)
        self.assertEqual(
            self.client.get(custom_url).status_code, status.HTTP_404_NOT_FOUND
        )
        self.assertEqual(
            self.client.patch(
                custom_url, {"name": "Hijacked"}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(custom_url).status_code, status.HTTP_404_NOT_FOUND
        )

        # User 1 can read system category, cannot edit or delete it
        self.client.force_authenticate(user=self.user1)
        self.assertEqual(
            self.client.get(sys_url).status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            self.client.patch(
                sys_url, {"name": "Modified System"}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(sys_url).status_code, status.HTTP_403_FORBIDDEN
        )

        # User 1 can edit and soft-delete their custom category
        patch_res = self.client.patch(
            custom_url,
            {"name": "Photography", "color": "#8B5CF6"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["name"], "Photography")

        del_res = self.client.delete(custom_url)
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(del_res.data["is_active"])
        custom_cat.refresh_from_db()
        self.assertFalse(custom_cat.is_active)
