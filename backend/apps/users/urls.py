"""URL routes for authentication and user profile endpoints."""

from django.urls import path
from .views import (
    ChangePasswordView,
    CsrfTokenView,
    CurrentUserView,
    CustomTokenRefreshView,
    EmailChangeRequestView,
    LoginView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RegisterView,
    ResendVerificationView,
    VerifyEmailChangeView,
    VerifyEmailView,
)

app_name = "users"

urlpatterns = [
    path("auth/csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/verify-email/", VerifyEmailView.as_view(), name="auth-verify-email"),
    path(
        "auth/resend-verification/",
        ResendVerificationView.as_view(),
        name="auth-resend-verification",
    ),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path(
        "auth/token/refresh/",
        CustomTokenRefreshView.as_view(),
        name="auth-token-refresh",
    ),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path(
        "auth/password-reset/request/",
        PasswordResetRequestView.as_view(),
        name="auth-password-reset-request",
    ),
    path(
        "auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path(
        "auth/verify-email-change/",
        VerifyEmailChangeView.as_view(),
        name="auth-verify-email-change",
    ),
    path("users/me/", CurrentUserView.as_view(), name="users-me"),
    path(
        "users/change-password/",
        ChangePasswordView.as_view(),
        name="users-change-password",
    ),
    path(
        "users/change-email/request/",
        EmailChangeRequestView.as_view(),
        name="users-change-email-request",
    ),
]
