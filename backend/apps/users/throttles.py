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
