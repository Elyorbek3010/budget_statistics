"""Tests for the custom User model and UserManager."""

import uuid
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from apps.users.models import User


class UserModelTests(TestCase):
    """Test suite for custom email-based User model."""

    def test_custom_user_model_registration(self) -> None:
        self.assertEqual(settings.AUTH_USER_MODEL, "users.User")
        self.assertIs(get_user_model(), User)
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertEqual(User.REQUIRED_FIELDS, [])

    def test_create_user_success(self) -> None:
        user = User.objects.create_user(
            email="alice@example.com",
            password="StrongPassword123!",
            first_name="Alice",
            last_name="Smith",
        )
        self.assertIsInstance(user.id, uuid.UUID)
        self.assertEqual(user.email, "alice@example.com")
        self.assertEqual(user.first_name, "Alice")
        self.assertEqual(user.last_name, "Smith")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertIsNotNone(user.date_joined)
        self.assertIsNotNone(user.updated_at)

    def test_create_user_requires_email(self) -> None:
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="StrongPassword123!")

    def test_email_normalization(self) -> None:
        user = User.objects.create_user(
            email="  Bob@EXAMPLE.COM  ",
            password="StrongPassword123!",
        )
        self.assertEqual(user.email, "Bob@example.com")

    def test_duplicate_email_rejected(self) -> None:
        User.objects.create_user(
            email="duplicate@example.com",
            password="StrongPassword123!",
        )
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                email="duplicate@example.com",
                password="AnotherPassword123!",
            )

    def test_password_is_hashed(self) -> None:
        raw_password = "StrongPassword123!"
        user = User.objects.create_user(
            email="hash@example.com",
            password=raw_password,
        )
        self.assertNotEqual(user.password, raw_password)
        self.assertTrue(user.check_password(raw_password))
        self.assertFalse(user.check_password("wrong-password"))

    def test_create_superuser_success(self) -> None:
        admin_user = User.objects.create_superuser(
            email="admin@example.com",
            password="AdminPassword123!",
        )
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.is_active)

    def test_create_superuser_invalid_flags(self) -> None:
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="badadmin1@example.com",
                password="AdminPassword123!",
                is_staff=False,
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="badadmin2@example.com",
                password="AdminPassword123!",
                is_superuser=False,
            )


class AuthAPITests(APITestCase):
    """Comprehensive API tests for authentication, JWT, profile, and password."""

    def setUp(self) -> None:
        cache.clear()
        self.register_url = reverse("users:auth-register")
        self.login_url = reverse("users:auth-login")
        self.refresh_url = reverse("users:auth-token-refresh")
        self.logout_url = reverse("users:auth-logout")
        self.me_url = reverse("users:users-me")
        self.change_password_url = reverse("users:users-change-password")

    def _register_payload(self, **overrides: object) -> dict[str, object]:
        payload: dict[str, object] = {
            "email": "user@example.com",
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!",
            "first_name": "Ali",
            "last_name": "Valiyev",
        }
        payload.update(overrides)
        return payload

    def test_register_success_with_defaults(self) -> None:
        res = self.client.post(
            self.register_url,
            self._register_payload(email="  Ali@EXAMPLE.COM "),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", res.data)
        self.assertIn("tokens", res.data)
        self.assertIn("access", res.data["tokens"])
        self.assertNotIn("refresh", res.data["tokens"])
        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, res.cookies)
        self.assertEqual(res.data["user"]["email"], "Ali@example.com")
        self.assertEqual(res.data["user"]["preferred_language"], "uz")
        self.assertEqual(res.data["user"]["preferred_currency"], "UZS")
        self.assertEqual(res.data["user"]["theme"], "light")
        self.assertNotIn("password", res.data["user"])

    def test_register_duplicate_email_case_insensitive(self) -> None:
        User.objects.create_user(
            email="existing@example.com",
            password="StrongPassword123!",
        )
        res = self.client.post(
            self.register_url,
            self._register_payload(email="EXISTING@example.com"),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", res.data)

    def test_register_invalid_email(self) -> None:
        res = self.client.post(
            self.register_url,
            self._register_payload(email="not-an-email"),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", res.data)

    def test_register_weak_password(self) -> None:
        res = self.client.post(
            self.register_url,
            self._register_payload(password="12345", password_confirm="12345"),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_password_mismatch(self) -> None:
        res = self.client.post(
            self.register_url,
            self._register_payload(password_confirm="DifferentPassword123!"),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", res.data)

    def test_register_privileged_fields_rejected(self) -> None:
        res = self.client.post(
            self.register_url,
            self._register_payload(is_staff=True, is_superuser=True),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="user@example.com").exists())

    def test_login_success_and_case_insensitive_email(self) -> None:
        User.objects.create_user(
            email="LoginUser@Example.com",
            password="StrongPassword123!",
            first_name="Login",
        )
        res = self.client.post(
            self.login_url,
            {"email": "loginuser@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data["tokens"])
        self.assertNotIn("refresh", res.data["tokens"])
        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, res.cookies)
        self.assertEqual(res.data["user"]["email"], "LoginUser@example.com")

    def test_login_wrong_password_and_unknown_email_generic_error(self) -> None:
        User.objects.create_user(
            email="known@example.com",
            password="StrongPassword123!",
        )
        res_wrong_pw = self.client.post(
            self.login_url,
            {"email": "known@example.com", "password": "WrongPassword123!"},
            format="json",
        )
        res_unknown = self.client.post(
            self.login_url,
            {"email": "unknown@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(res_wrong_pw.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_unknown.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_wrong_pw.data["detail"], res_unknown.data["detail"])

    def test_jwt_refresh_rotation_and_old_token_invalidation(self) -> None:
        reg = self.client.post(
            self.register_url,
            self._register_payload(),
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        old_refresh = reg.data["tokens"]["refresh"]

        refreshed = self.client.post(
            self.refresh_url,
            {"refresh": old_refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)
        self.assertIn("access", refreshed.data)
        self.assertIn("refresh", refreshed.data)
        self.assertNotEqual(refreshed.data["refresh"], old_refresh)

        reuse_old = self.client.post(
            self.refresh_url,
            {"refresh": old_refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(reuse_old.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self) -> None:
        reg = self.client.post(
            self.register_url,
            self._register_payload(),
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        access = reg.data["tokens"]["access"]
        refresh = reg.data["tokens"]["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_res = self.client.post(
            self.logout_url,
            {"refresh": refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)

        refresh_after_logout = self.client.post(
            self.refresh_url,
            {"refresh": refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(refresh_after_logout.status_code, status.HTTP_401_UNAUTHORIZED)

        second_logout = self.client.post(
            self.logout_url,
            {"refresh": refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(second_logout.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profile_get_requires_auth_and_returns_user(self) -> None:
        unauth = self.client.get(self.me_url)
        self.assertEqual(unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        reg = self.client.post(self.register_url, self._register_payload(), format="json")
        access = reg.data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        res = self.client.get(self.me_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["email"], "user@example.com")
        self.assertIn("date_joined", res.data)

    def test_profile_patch_updates_allowed_and_rejects_protected(self) -> None:
        reg = self.client.post(self.register_url, self._register_payload(), format="json")
        access = reg.data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        res = self.client.patch(
            self.me_url,
            {
                "first_name": "Updated",
                "preferred_language": "en",
                "preferred_currency": "USD",
                "theme": "dark",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["first_name"], "Updated")
        self.assertEqual(res.data["preferred_language"], "en")
        self.assertEqual(res.data["preferred_currency"], "USD")
        self.assertEqual(res.data["theme"], "dark")

        for protected_payload in [
            {"email": "hacked@example.com"},
            {"password": "NewPassword123!"},
            {"is_staff": True},
            {"is_superuser": True},
            {"is_active": False},
        ]:
            rejected = self.client.patch(self.me_url, protected_payload, format="json")
            self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

    def test_change_password_success_and_invalidates_refresh_tokens(self) -> None:
        reg = self.client.post(
            self.register_url,
            self._register_payload(),
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        access = reg.data["tokens"]["access"]
        refresh = reg.data["tokens"]["refresh"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        res = self.client.post(
            self.change_password_url,
            {
                "current_password": "StrongPassword123!",
                "new_password": "NewStrongPassword456!",
                "new_password_confirm": "NewStrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        refresh_res = self.client.post(
            self.refresh_url,
            {"refresh": refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(refresh_res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials()
        login_new = self.client.post(
            self.login_url,
            {"email": "user@example.com", "password": "NewStrongPassword456!"},
            format="json",
        )
        self.assertEqual(login_new.status_code, status.HTTP_200_OK)

    def test_change_password_validation_errors(self) -> None:
        reg = self.client.post(self.register_url, self._register_payload(), format="json")
        access = reg.data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        wrong_current = self.client.post(
            self.change_password_url,
            {
                "current_password": "WrongPassword123!",
                "new_password": "NewStrongPassword456!",
                "new_password_confirm": "NewStrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(wrong_current.status_code, status.HTTP_400_BAD_REQUEST)

        weak_new = self.client.post(
            self.change_password_url,
            {
                "current_password": "StrongPassword123!",
                "new_password": "123",
                "new_password_confirm": "123",
            },
            format="json",
        )
        self.assertEqual(weak_new.status_code, status.HTTP_400_BAD_REQUEST)

        mismatch = self.client.post(
            self.change_password_url,
            {
                "current_password": "StrongPassword123!",
                "new_password": "NewStrongPassword456!",
                "new_password_confirm": "MismatchPassword789!",
            },
            format="json",
        )
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)

    def test_httponly_cookie_refresh_and_logout_flow(self) -> None:
        reg = self.client.post(self.register_url, self._register_payload(), format="json")
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, reg.cookies)
        cookie = reg.cookies[settings.JWT_REFRESH_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])

        refreshed = self.client.post(self.refresh_url, {}, format="json")
        self.assertEqual(refreshed.status_code, status.HTTP_200_OK)
        self.assertIn("access", refreshed.data)
        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, refreshed.cookies)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refreshed.data['access']}"
        )
        logout_res = self.client.post(self.logout_url, {}, format="json")
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)
        self.assertEqual(
            logout_res.cookies[settings.JWT_REFRESH_COOKIE_NAME].value, ""
        )


class BrowserSecurityAuditTests(APITestCase):
    """Security audit tests for browser cookie auth, CSRF, and mobile compatibility."""

    def setUp(self) -> None:
        cache.clear()
        self.csrf_client = APIClient(enforce_csrf_checks=True)
        self.csrf_url = reverse("users:auth-csrf")
        self.register_url = reverse("users:auth-register")
        self.login_url = reverse("users:auth-login")
        self.refresh_url = reverse("users:auth-token-refresh")
        self.logout_url = reverse("users:auth-logout")

    def test_browser_register_and_login_omit_refresh_from_json_and_set_httponly_cookie(
        self,
    ) -> None:
        csrf_res = self.csrf_client.get(self.csrf_url)
        self.assertEqual(csrf_res.status_code, status.HTTP_200_OK)
        valid_csrf = csrf_res.data["csrfToken"]

        reg = self.csrf_client.post(
            self.register_url,
            {
                "email": "browser@example.com",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "first_name": "Web",
                "last_name": "User",
            },
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", reg.data["tokens"])
        self.assertNotIn("refresh", reg.data["tokens"])
        cookie = reg.cookies[settings.JWT_REFRESH_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["path"], settings.JWT_REFRESH_COOKIE_PATH)

        login = self.csrf_client.post(
            self.login_url,
            {"email": "browser@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data["tokens"])
        self.assertNotIn("refresh", login.data["tokens"])
        self.assertTrue(login.cookies[settings.JWT_REFRESH_COOKIE_NAME]["httponly"])

    def test_browser_register_and_login_require_valid_csrf(self) -> None:
        reg_missing = self.csrf_client.post(
            self.register_url,
            {
                "email": "nocsrf@example.com",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "first_name": "No",
                "last_name": "Csrf",
            },
            format="json",
        )
        self.assertEqual(reg_missing.status_code, status.HTTP_403_FORBIDDEN)

        csrf_res = self.csrf_client.get(self.csrf_url)
        valid_csrf = csrf_res.data["csrfToken"]

        reg_valid = self.csrf_client.post(
            self.register_url,
            {
                "email": "withcsrf@example.com",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "first_name": "With",
                "last_name": "Csrf",
            },
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(reg_valid.status_code, status.HTTP_201_CREATED)

        login_missing = self.csrf_client.post(
            self.login_url,
            {"email": "withcsrf@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_missing.status_code, status.HTTP_403_FORBIDDEN)

        login_invalid = self.csrf_client.post(
            self.login_url,
            {"email": "withcsrf@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assertEqual(login_invalid.status_code, status.HTTP_403_FORBIDDEN)

        login_valid = self.csrf_client.post(
            self.login_url,
            {"email": "withcsrf@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(login_valid.status_code, status.HTTP_200_OK)

    def test_mobile_register_and_login_work_without_csrf(self) -> None:
        reg = self.csrf_client.post(
            self.register_url,
            {
                "email": "mobile@example.com",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "first_name": "Mobile",
                "last_name": "User",
            },
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", reg.data["tokens"])
        self.assertIn("refresh", reg.data["tokens"])

        login = self.csrf_client.post(
            self.login_url,
            {"email": "mobile@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data["tokens"])
        self.assertIn("refresh", login.data["tokens"])

    def test_csrf_required_on_cookie_refresh_and_logout(self) -> None:
        csrf_res = self.csrf_client.get(self.csrf_url)
        self.assertEqual(csrf_res.status_code, status.HTTP_200_OK)
        valid_csrf = csrf_res.data["csrfToken"]

        reg = self.csrf_client.post(
            self.register_url,
            {
                "email": "csrf@example.com",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "first_name": "Csrf",
                "last_name": "User",
            },
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        access = reg.data["tokens"]["access"]

        missing_csrf_refresh = self.csrf_client.post(self.refresh_url, {}, format="json")
        self.assertEqual(missing_csrf_refresh.status_code, status.HTTP_403_FORBIDDEN)

        invalid_csrf_refresh = self.csrf_client.post(
            self.refresh_url,
            {},
            format="json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assertEqual(invalid_csrf_refresh.status_code, status.HTTP_403_FORBIDDEN)

        valid_refresh = self.csrf_client.post(
            self.refresh_url,
            {},
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(valid_refresh.status_code, status.HTTP_200_OK)
        self.assertIn("access", valid_refresh.data)
        self.assertNotIn("refresh", valid_refresh.data)

        self.csrf_client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {valid_refresh.data['access']}"
        )
        missing_csrf_logout = self.csrf_client.post(self.logout_url, {}, format="json")
        self.assertEqual(missing_csrf_logout.status_code, status.HTTP_403_FORBIDDEN)

        invalid_csrf_logout = self.csrf_client.post(
            self.logout_url,
            {},
            format="json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assertEqual(invalid_csrf_logout.status_code, status.HTTP_403_FORBIDDEN)

        valid_logout = self.csrf_client.post(
            self.logout_url,
            {},
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(valid_logout.status_code, status.HTTP_200_OK)
        self.assertEqual(
            valid_logout.cookies[settings.JWT_REFRESH_COOKIE_NAME].value, ""
        )
        self.assertNotEqual(access, "")
