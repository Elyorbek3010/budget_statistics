"""Rate-limiting throttles for authentication endpoints."""

from rest_framework.throttling import AnonRateThrottle


class RegisterRateThrottle(AnonRateThrottle):
    """Throttle for user registration requests."""

    scope = "auth_register"


class LoginRateThrottle(AnonRateThrottle):
    """Throttle for login attempts."""

    scope = "auth_login"


class TokenRefreshRateThrottle(AnonRateThrottle):
    """Throttle for JWT refresh requests."""

    scope = "auth_refresh"


class ResendVerificationRateThrottle(AnonRateThrottle):
    """Throttle for resend email verification requests."""

    scope = "auth_resend_verification"


class PasswordResetRequestRateThrottle(AnonRateThrottle):
    """Throttle for password reset request emails."""

    scope = "auth_password_reset_request"


class PasswordResetConfirmRateThrottle(AnonRateThrottle):
    """Throttle for password reset confirmation submissions."""

    scope = "auth_password_reset_confirm"


class EmailChangeRateThrottle(AnonRateThrottle):
    """Throttle for authenticated email change requests."""

    scope = "auth_email_change"
