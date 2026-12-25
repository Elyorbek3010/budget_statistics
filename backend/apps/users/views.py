"""Authentication and user profile views."""

from django.conf import settings
from django.db import transaction
from django.middleware.csrf import CsrfViewMiddleware, get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from .serializers import (
    AuthResponseSerializer,
    ChangePasswordSerializer,
    DetailResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    RegisterSerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
    build_tokens_for_user,
)
from .throttles import (
    LoginRateThrottle,
    RegisterRateThrottle,
    TokenRefreshRateThrottle,
)


class CsrfTokenResponseSerializer(serializers.Serializer):
    """OpenAPI schema serializer for CSRF token bootstrap response."""

    csrfToken = serializers.CharField()


def _is_mobile_client(request: Request) -> bool:
    """Return True only when the client explicitly opts into mobile JSON token mode."""
    return request.headers.get("X-Client-Type", "").strip().lower() == "mobile"


def _enforce_csrf(request: Request) -> None:
    """Validate CSRF token for cookie-authenticated unsafe requests."""
    middleware = CsrfViewMiddleware(lambda _req: Response())
    reason = middleware.process_view(request._request, None, (), {})
    if reason is not None:
        raise PermissionDenied("CSRF verification failed.")


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Attach the refresh token as an HttpOnly cookie for browser clients."""
    max_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(
        key=settings.JWT_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age,
        path=settings.JWT_REFRESH_COOKIE_PATH,
        secure=settings.JWT_REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Clear the HttpOnly refresh token cookie using matching attributes."""
    response.set_cookie(
        key=settings.JWT_REFRESH_COOKIE_NAME,
        value="",
        max_age=0,
        expires="Thu, 01 Jan 1970 00:00:00 GMT",
        path=settings.JWT_REFRESH_COOKIE_PATH,
        secure=settings.JWT_REFRESH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.JWT_REFRESH_COOKIE_SAMESITE,
    )


class CsrfTokenView(APIView):
    """Issue a CSRF cookie and token for browser clients."""

    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    @extend_schema(
        tags=["Auth"],
        summary="Obtain CSRF token for cookie-authenticated requests",
        auth=[],
        responses={200: CsrfTokenResponseSerializer},
    )
    def get(self, request: Request) -> Response:
        return Response(
            {"csrfToken": get_token(request._request)},
            status=status.HTTP_200_OK,
        )


class RegisterView(APIView):
    """Register a new user account and issue JWT tokens."""

    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Register a new user",
        auth=[],
        request=RegisterSerializer,
        responses={
            201: AuthResponseSerializer,
            400: OpenApiResponse(description="Validation error"),
            403: OpenApiResponse(description="CSRF verification failed"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request) -> Response:
        is_mobile = _is_mobile_client(request)
        if not is_mobile:
            _enforce_csrf(request)

        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = build_tokens_for_user(user)

        if is_mobile:
            return Response(
                {
                    "user": UserSerializer(user).data,
                    "tokens": tokens,
                },
                status=status.HTTP_201_CREATED,
            )

        get_token(request._request)
        response = Response(
            {
                "user": UserSerializer(user).data,
                "tokens": {"access": tokens["access"]},
            },
            status=status.HTTP_201_CREATED,
        )
        _set_refresh_cookie(response, tokens["refresh"])
        return response


class LoginView(APIView):
    """Authenticate user with email and password."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Log in with email and password",
        auth=[],
        request=LoginSerializer,
        responses={
            200: AuthResponseSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(
                response=DetailResponseSerializer,
                description="Invalid email or password",
            ),
            403: OpenApiResponse(description="CSRF verification failed"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request) -> Response:
        is_mobile = _is_mobile_client(request)
        if not is_mobile:
            _enforce_csrf(request)

        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        tokens = build_tokens_for_user(user)

        if is_mobile:
            return Response(
                {
                    "user": UserSerializer(user).data,
                    "tokens": tokens,
                },
                status=status.HTTP_200_OK,
            )

        get_token(request._request)
        response = Response(
            {
                "user": UserSerializer(user).data,
                "tokens": {"access": tokens["access"]},
            },
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, tokens["refresh"])
        return response


class CustomTokenRefreshView(TokenRefreshView):
    """Refresh an access token using a valid refresh token (with rotation)."""

    permission_classes = [AllowAny]
    throttle_classes = [TokenRefreshRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Refresh JWT access token",
        auth=[],
        responses={
            401: OpenApiResponse(description="Invalid or expired refresh token"),
            403: OpenApiResponse(description="CSRF verification failed"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request, *args: object, **kwargs: object) -> Response:
        is_mobile = _is_mobile_client(request)
        if is_mobile:
            data = request.data.copy() if isinstance(request.data, dict) else {}
        else:
            _enforce_csrf(request)
            cookie_token = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
            data = {"refresh": cookie_token} if cookie_token else {}

        serializer = self.get_serializer(data=data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if is_mobile:
            return Response(serializer.validated_data, status=status.HTTP_200_OK)

        rotated_refresh = serializer.validated_data.get("refresh")
        response = Response(
            {"access": serializer.validated_data["access"]},
            status=status.HTTP_200_OK,
        )
        if rotated_refresh:
            _set_refresh_cookie(response, str(rotated_refresh))
        return response


class LogoutView(APIView):
    """Blacklist the provided refresh token to log out the current user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Log out and blacklist refresh token",
        request=LogoutSerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(
                response=DetailResponseSerializer,
                description="Invalid, expired, or unauthorized refresh token",
            ),
            401: OpenApiResponse(description="Authentication required"),
            403: OpenApiResponse(description="CSRF verification failed"),
        },
    )
    def post(self, request: Request) -> Response:
        is_mobile = _is_mobile_client(request)
        if not is_mobile:
            _enforce_csrf(request)

        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_token = (
            serializer.validated_data.get("refresh")
            if is_mobile
            else request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME, "")
        )
        if not raw_token:
            return Response(
                {"detail": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token = RefreshToken(raw_token)
            if str(token.get("user_id")) != str(request.user.id):
                return Response(
                    {"detail": "Invalid or expired refresh token."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            token.blacklist()
        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        response = Response(
            {"detail": "Successfully logged out."},
            status=status.HTTP_200_OK,
        )
        if not is_mobile:
            _clear_refresh_cookie(response)
        return response


class CurrentUserView(APIView):
    """Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Users"],
        summary="Get current user profile",
        responses={
            200: UserSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request: Request) -> Response:
        return Response(
            UserSerializer(request.user).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        tags=["Users"],
        summary="Update current user profile",
        request=UserProfileUpdateSerializer,
        responses={
            200: UserSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def patch(self, request: Request) -> Response:
        serializer = UserProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            UserSerializer(user).data,
            status=status.HTTP_200_OK,
        )


class ChangePasswordView(APIView):
    """Change the authenticated user's password and revoke existing refresh tokens."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Users"],
        summary="Change current user password",
        request=ChangePasswordSerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        with transaction.atomic():
            user.set_password(serializer.validated_data["new_password"])
            user.save(update_fields=["password", "updated_at"])

            outstanding_tokens = OutstandingToken.objects.filter(user=user)
            for outstanding in outstanding_tokens:
                BlacklistedToken.objects.get_or_create(token=outstanding)

        return Response(
            {"detail": "Password updated successfully. Please log in again."},
            status=status.HTTP_200_OK,
        )
