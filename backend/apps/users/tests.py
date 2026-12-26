"""Tests for the custom User model, Auth API, Email Verification, and Password Recovery."""

import uuid
from datetime import timedelta
from unittest.mock import patch
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from apps.users.models import EmailActionToken, User
from apps.users.token_services import hash_token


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
        self.assertFalse(user.is_email_verified)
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
        self.assertTrue(admin_user.is_email_verified)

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
        self.verify_email_url = reverse("users:auth-verify-email")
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

    def _register_verify_and_login(
        self, *, mobile: bool = False, **overrides: object
    ):
        headers = {"HTTP_X_CLIENT_TYPE": "mobile"} if mobile else {}
        with patch("apps.users.views.send_verification_email") as mock_send:
            reg = self.client.post(
                self.register_url,
                self._register_payload(**overrides),
                format="json",
                **headers,
            )
            self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
            raw_token = mock_send.call_args.kwargs["raw_token"]

        verify_res = self.client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)

        email = str(overrides.get("email", "user@example.com")).strip()
        password = str(overrides.get("password", "StrongPassword123!"))
        return self.client.post(
            self.login_url,
            {"email": email, "password": password},
            format="json",
            **headers,
        )

    def test_register_success_with_defaults(self) -> None:
        with patch("apps.users.views.send_verification_email") as mock_send:
            res = self.client.post(
                self.register_url,
                self._register_payload(email="  Ali@EXAMPLE.COM "),
                format="json",
            )
            mock_send.assert_called_once()
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("user", res.data)
        self.assertTrue(res.data["email_verification_required"])
        self.assertNotIn("tokens", res.data)
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, res.cookies)
        self.assertEqual(res.data["user"]["email"], "Ali@example.com")
        self.assertFalse(res.data["user"]["is_email_verified"])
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
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )
        with patch("apps.users.views.send_verification_email") as mock_send:
            res = self.client.post(
                self.login_url,
                {
                    "email": "loginuser@example.com",
                    "password": "StrongPassword123!",
                },
                format="json",
            )
            mock_send.assert_not_called()
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data["tokens"])
        self.assertNotIn("refresh", res.data["tokens"])
        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, res.cookies)
        self.assertEqual(res.data["user"]["email"], "LoginUser@example.com")

    def test_login_wrong_password_and_unknown_email_generic_error(self) -> None:
        User.objects.create_user(
            email="known@example.com",
            password="StrongPassword123!",
            is_email_verified=True,
            email_verified_at=timezone.now(),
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
        login = self._register_verify_and_login(mobile=True)
        old_refresh = login.data["tokens"]["refresh"]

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
        login = self._register_verify_and_login(mobile=True)
        access = login.data["tokens"]["access"]
        refresh = login.data["tokens"]["refresh"]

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
        self.assertEqual(
            refresh_after_logout.status_code, status.HTTP_401_UNAUTHORIZED
        )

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

        login = self._register_verify_and_login()
        access = login.data["tokens"]["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        res = self.client.get(self.me_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["email"], "user@example.com")
        self.assertTrue(res.data["is_email_verified"])
        self.assertIn("date_joined", res.data)

    def test_profile_patch_updates_allowed_and_rejects_protected(self) -> None:
        login = self._register_verify_and_login()
        access = login.data["tokens"]["access"]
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
            rejected = self.client.patch(
                self.me_url, protected_payload, format="json"
            )
            self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

    def test_change_password_success_and_invalidates_refresh_tokens(self) -> None:
        login = self._register_verify_and_login(mobile=True)
        access = login.data["tokens"]["access"]
        refresh = login.data["tokens"]["refresh"]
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
            {
                "email": "user@example.com",
                "password": "NewStrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(login_new.status_code, status.HTTP_200_OK)

    def test_change_password_validation_errors(self) -> None:
        login = self._register_verify_and_login()
        access = login.data["tokens"]["access"]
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
        login = self._register_verify_and_login()
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn(settings.JWT_REFRESH_COOKIE_NAME, login.cookies)
        cookie = login.cookies[settings.JWT_REFRESH_COOKIE_NAME]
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
        self.verify_email_url = reverse("users:auth-verify-email")
        self.login_url = reverse("users:auth-login")
        self.refresh_url = reverse("users:auth-token-refresh")
        self.logout_url = reverse("users:auth-logout")

    def test_browser_register_and_login_omit_refresh_from_json_and_set_httponly_cookie(
        self,
    ) -> None:
        csrf_res = self.csrf_client.get(self.csrf_url)
        self.assertEqual(csrf_res.status_code, status.HTTP_200_OK)
        valid_csrf = csrf_res.data["csrfToken"]

        with patch("apps.users.views.send_verification_email") as mock_send:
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
            raw_token = mock_send.call_args.kwargs["raw_token"]
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("tokens", reg.data)
        self.assertNotIn(settings.JWT_REFRESH_COOKIE_NAME, reg.cookies)

        verify_res = self.csrf_client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)

        login = self.csrf_client.post(
            self.login_url,
            {"email": "browser@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertIn("access", login.data["tokens"])
        self.assertNotIn("refresh", login.data["tokens"])
        cookie = login.cookies[settings.JWT_REFRESH_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["path"], settings.JWT_REFRESH_COOKIE_PATH)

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

        with patch("apps.users.views.send_verification_email") as mock_send:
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
            raw_token = mock_send.call_args.kwargs["raw_token"]
        self.assertEqual(reg_valid.status_code, status.HTTP_201_CREATED)
        self.csrf_client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )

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
        with patch("apps.users.views.send_verification_email") as mock_send:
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
            raw_token = mock_send.call_args.kwargs["raw_token"]
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("tokens", reg.data)

        self.csrf_client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )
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
        valid_csrf = csrf_res.data["csrfToken"]

        with patch("apps.users.views.send_verification_email") as mock_send:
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
            raw_token = mock_send.call_args.kwargs["raw_token"]
        self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
        self.csrf_client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )
        login = self.csrf_client.post(
            self.login_url,
            {"email": "csrf@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CSRFTOKEN=valid_csrf,
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)

        missing_csrf_refresh = self.csrf_client.post(
            self.refresh_url, {}, format="json"
        )
        self.assertEqual(
            missing_csrf_refresh.status_code, status.HTTP_403_FORBIDDEN
        )

        invalid_csrf_refresh = self.csrf_client.post(
            self.refresh_url,
            {},
            format="json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assertEqual(
            invalid_csrf_refresh.status_code, status.HTTP_403_FORBIDDEN
        )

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
        missing_csrf_logout = self.csrf_client.post(
            self.logout_url, {}, format="json"
        )
        self.assertEqual(
            missing_csrf_logout.status_code, status.HTTP_403_FORBIDDEN
        )

        invalid_csrf_logout = self.csrf_client.post(
            self.logout_url,
            {},
            format="json",
            HTTP_X_CSRFTOKEN="invalid-csrf-token",
        )
        self.assertEqual(
            invalid_csrf_logout.status_code, status.HTTP_403_FORBIDDEN
        )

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


class EmailVerificationAndPasswordRecoveryTests(APITestCase):
    """Tests for Task 012 email verification, password recovery, and email change."""

    def setUp(self) -> None:
        cache.clear()
        self.register_url = reverse("users:auth-register")
        self.verify_email_url = reverse("users:auth-verify-email")
        self.resend_url = reverse("users:auth-resend-verification")
        self.login_url = reverse("users:auth-login")
        self.refresh_url = reverse("users:auth-token-refresh")
        self.reset_req_url = reverse("users:auth-password-reset-request")
        self.reset_confirm_url = reverse("users:auth-password-reset-confirm")
        self.email_change_req_url = reverse("users:users-change-email-request")
        self.email_change_verify_url = reverse("users:auth-verify-email-change")

    def test_unverified_user_cannot_login_and_token_is_hashed(self) -> None:
        with patch("apps.users.views.send_verification_email") as mock_send:
            reg = self.client.post(
                self.register_url,
                {
                    "email": "unverified@example.com",
                    "password": "StrongPassword123!",
                    "password_confirm": "StrongPassword123!",
                    "first_name": "Un",
                    "last_name": "Verified",
                },
                format="json",
            )
            self.assertEqual(reg.status_code, status.HTTP_201_CREATED)
            raw_token = mock_send.call_args.kwargs["raw_token"]

        token_obj = EmailActionToken.objects.get(
            purpose=EmailActionToken.Purpose.VERIFY_EMAIL
        )
        self.assertNotEqual(token_obj.token_hash, raw_token)
        self.assertEqual(token_obj.token_hash, hash_token(raw_token))

        # Cannot log in before verification
        blocked = self.client.post(
            self.login_url,
            {
                "email": "unverified@example.com",
                "password": "StrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_401_UNAUTHORIZED)

        # Invalid token fails
        invalid = self.client.post(
            self.verify_email_url, {"token": "wrong-token"}, format="json"
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid token succeeds
        verified = self.client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)

        # Reused token fails
        reused = self.client.post(
            self.verify_email_url, {"token": raw_token}, format="json"
        )
        self.assertEqual(reused.status_code, status.HTTP_400_BAD_REQUEST)

        # Now login succeeds without sending another email
        with patch("apps.users.views.send_verification_email") as mock_send:
            login = self.client.post(
                self.login_url,
                {
                    "email": "unverified@example.com",
                    "password": "StrongPassword123!",
                },
                format="json",
            )
            self.assertEqual(login.status_code, status.HTTP_200_OK)
            mock_send.assert_not_called()

    def test_expired_verification_token_fails_and_resend_rate_limited(self) -> None:
        with patch("apps.users.views.send_verification_email") as mock_send:
            self.client.post(
                self.register_url,
                {
                    "email": "expire@example.com",
                    "password": "StrongPassword123!",
                    "password_confirm": "StrongPassword123!",
                    "first_name": "Ex",
                    "last_name": "Pire",
                },
                format="json",
            )
            old_token = mock_send.call_args.kwargs["raw_token"]

        EmailActionToken.objects.filter(
            token_hash=hash_token(old_token)
        ).update(expires_at=timezone.now() - timedelta(minutes=1))

        expired_res = self.client.post(
            self.verify_email_url, {"token": old_token}, format="json"
        )
        self.assertEqual(expired_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Resend issues fresh token
        with patch("apps.users.views.send_verification_email") as mock_send:
            r1 = self.client.post(
                self.resend_url, {"email": "expire@example.com"}, format="json"
            )
            self.assertEqual(r1.status_code, status.HTTP_200_OK)
            new_token = mock_send.call_args.kwargs["raw_token"]

        self.assertNotEqual(old_token, new_token)
        self.assertEqual(
            self.client.post(
                self.verify_email_url, {"token": new_token}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )

        # Rate limit (5/hour default) triggers 429
        for _ in range(4):
            self.client.post(
                self.resend_url, {"email": "nobody@example.com"}, format="json"
            )
        throttled = self.client.post(
            self.resend_url, {"email": "nobody@example.com"}, format="json"
        )
        self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_password_recovery_generic_single_use_and_revokes_sessions(self) -> None:
        User.objects.create_user(
            email="recover@example.com",
            password="OldPassword123!",
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )
        login = self.client.post(
            self.login_url,
            {"email": "recover@example.com", "password": "OldPassword123!"},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        old_refresh = login.data["tokens"]["refresh"]

        # Unknown email receives same generic response
        with patch("apps.users.views.send_password_reset_email") as mock_send:
            unknown_res = self.client.post(
                self.reset_req_url,
                {"email": "missing@example.com"},
                format="json",
            )
            known_res = self.client.post(
                self.reset_req_url,
                {"email": "recover@example.com"},
                format="json",
            )
            self.assertEqual(unknown_res.status_code, status.HTTP_200_OK)
            self.assertEqual(known_res.status_code, status.HTTP_200_OK)
            self.assertEqual(unknown_res.data["detail"], known_res.data["detail"])
            mock_send.assert_called_once()
            reset_token = mock_send.call_args.kwargs["raw_token"]

        confirm = self.client.post(
            self.reset_confirm_url,
            {
                "token": reset_token,
                "new_password": "RecoveredPassword456!",
                "new_password_confirm": "RecoveredPassword456!",
            },
            format="json",
        )
        self.assertEqual(confirm.status_code, status.HTTP_200_OK)

        # Token is single-use
        reuse = self.client.post(
            self.reset_confirm_url,
            {
                "token": reset_token,
                "new_password": "AnotherPassword789!",
                "new_password_confirm": "AnotherPassword789!",
            },
            format="json",
        )
        self.assertEqual(reuse.status_code, status.HTTP_400_BAD_REQUEST)

        # Existing refresh token was revoked
        refresh_res = self.client.post(
            self.refresh_url,
            {"refresh": old_refresh},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.assertEqual(refresh_res.status_code, status.HTTP_401_UNAUTHORIZED)

        # New password works
        new_login = self.client.post(
            self.login_url,
            {
                "email": "recover@example.com",
                "password": "RecoveredPassword456!",
            },
            format="json",
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)

    def test_email_change_verification_flow(self) -> None:
        user = User.objects.create_user(
            email="old@example.com",
            password="StrongPassword123!",
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )
        login = self.client.post(
            self.login_url,
            {"email": "old@example.com", "password": "StrongPassword123!"},
            format="json",
            HTTP_X_CLIENT_TYPE="mobile",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['tokens']['access']}"
        )

        with patch(
            "apps.users.views.send_email_change_verification_email"
        ) as mock_send:
            req = self.client.post(
                self.email_change_req_url,
                {
                    "new_email": "new@example.com",
                    "password": "StrongPassword123!",
                },
                format="json",
            )
            self.assertEqual(req.status_code, status.HTTP_200_OK)
            change_token = mock_send.call_args.kwargs["raw_token"]

        # Email has NOT changed yet before verification
        user.refresh_from_db()
        self.assertEqual(user.email, "old@example.com")

        self.client.credentials()
        verify = self.client.post(
            self.email_change_verify_url, {"token": change_token}, format="json"
        )
        self.assertEqual(verify.status_code, status.HTTP_200_OK)

        user.refresh_from_db()
        self.assertEqual(user.email, "new@example.com")
        self.assertTrue(user.is_email_verified)
