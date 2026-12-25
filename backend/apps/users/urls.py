"""URL routes for authentication and user profile endpoints."""

from django.urls import path
from .views import (
    ChangePasswordView,
    CsrfTokenView,
    CurrentUserView,
    CustomTokenRefreshView,
    LoginView,
    LogoutView,
    RegisterView,
)

app_name = "users"

urlpatterns = [
    path("auth/csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path(
        "auth/token/refresh/",
        CustomTokenRefreshView.as_view(),
        name="auth-token-refresh",
    ),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("users/me/", CurrentUserView.as_view(), name="users-me"),
    path(
        "users/change-password/",
        ChangePasswordView.as_view(),
        name="users-change-password",
    ),
]
