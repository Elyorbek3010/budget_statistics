"""Authentication and user profile views."""

import logging
from django.conf import settings
from django.db import transaction
from django.middleware.csrf import CsrfViewMiddleware, get_token
from django.utils import timezone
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
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from .email_service import (
    EmailDeliveryError,
    send_email_change_verification_email,
    send_password_reset_email,
    send_verification_email,
)
from .models import EmailActionToken, User
from .serializers import (
    AuthResponseSerializer,
    ChangePasswordSerializer,
    DetailResponseSerializer,
    EmailChangeRequestSerializer,
    EmailOnlySerializer,
    LoginSerializer,
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    RegisterResponseSerializer,
    RegisterSerializer,
    TokenOnlySerializer,
    UserProfileUpdateSerializer,
    UserSerializer,
    build_tokens_for_user,
)
from .throttles import (
    EmailChangeRateThrottle,
    LoginRateThrottle,
    PasswordResetConfirmRateThrottle,
    PasswordResetRequestRateThrottle,
    RegisterRateThrottle,
    ResendVerificationRateThrottle,
    TokenRefreshRateThrottle,
)
from .token_services import (
    consume_email_action_token,
    issue_email_action_token,
    revoke_all_user_refresh_tokens,
)

logger = logging.getLogger(__name__)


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
    """Register an unverified user account and send a verification email."""

    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Register a new user (requires email verification before login)",
        auth=[],
        request=RegisterSerializer,
        responses={
            201: RegisterResponseSerializer,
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

        raw_token = issue_email_action_token(
            user=user,
            purpose=EmailActionToken.Purpose.VERIFY_EMAIL,
            expires_in_hours=settings.EMAIL_VERIFICATION_TOKEN_HOURS,
        )
        try:
            send_verification_email(to_email=user.email, raw_token=raw_token)
        except EmailDeliveryError:
            logger.warning(
                "Verification email delivery failed for user_id=%s", user.id
            )

        if not is_mobile:
            get_token(request._request)

        return Response(
            {
                "user": UserSerializer(user).data,
                "email_verification_required": True,
                "detail": (
                    "Account created. Please verify your email address before signing in."
                ),
            },
            status=status.HTTP_201_CREATED,
        )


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

        # Ensure unverified or inactive accounts cannot refresh tokens BEFORE rotation/blacklisting
        raw_refresh = data.get("refresh")
        if raw_refresh:
            try:
                parsed = RefreshToken(raw_refresh)
                user = User.objects.filter(id=parsed.get("user_id")).first()
                if user is None or not user.is_active or not user.is_email_verified:
                    return Response(
                        {"detail": "Invalid or expired refresh token."},
                        status=status.HTTP_401_UNAUTHORIZED,
                    )
            except TokenError:
                return Response(
                    {"detail": "Invalid or expired refresh token."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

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
            revoke_all_user_refresh_tokens(user)

        return Response(
            {"detail": "Password updated successfully. Please log in again."},
            status=status.HTTP_200_OK,
        )


class VerifyEmailView(APIView):
    """Verify a user's email address using a single-use hashed token."""

    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetConfirmRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Verify email address",
        auth=[],
        request=TokenOnlySerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(description="Invalid or expired token"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = TokenOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            token_obj = consume_email_action_token(
                raw_token=serializer.validated_data["token"],
                purpose=EmailActionToken.Purpose.VERIFY_EMAIL,
            )
            user = token_obj.user
            if not user.is_email_verified:
                user.is_email_verified = True
                user.email_verified_at = timezone.now()
                user.save(
                    update_fields=[
                        "is_email_verified",
                        "email_verified_at",
                        "updated_at",
                    ]
                )

        return Response(
            {"detail": "Email verified successfully. You can now sign in."},
            status=status.HTTP_200_OK,
        )


class ResendVerificationView(APIView):
    """Resend email verification link without leaking whether the email exists."""

    permission_classes = [AllowAny]
    throttle_classes = [ResendVerificationRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Resend email verification link",
        auth=[],
        request=EmailOnlySerializer,
        responses={
            200: DetailResponseSerializer,
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is not None and not user.is_email_verified:
            raw_token = issue_email_action_token(
                user=user,
                purpose=EmailActionToken.Purpose.VERIFY_EMAIL,
                expires_in_hours=settings.EMAIL_VERIFICATION_TOKEN_HOURS,
            )
            try:
                send_verification_email(to_email=user.email, raw_token=raw_token)
            except EmailDeliveryError:
                logger.warning(
                    "Resend verification email failed for user_id=%s", user.id
                )

        return Response(
            {
                "detail": (
                    "If an unverified account exists for that email, a verification link has been sent."
                )
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetRequestView(APIView):
    """Initiate password recovery with a generic response to prevent enumeration."""

    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRequestRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Request password reset link",
        auth=[],
        request=EmailOnlySerializer,
        responses={
            200: DetailResponseSerializer,
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = EmailOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is not None:
            raw_token = issue_email_action_token(
                user=user,
                purpose=EmailActionToken.Purpose.RESET_PASSWORD,
                expires_in_hours=settings.PASSWORD_RESET_TOKEN_HOURS,
            )
            try:
                send_password_reset_email(to_email=user.email, raw_token=raw_token)
            except EmailDeliveryError:
                logger.warning(
                    "Password reset email delivery failed for user_id=%s", user.id
                )

        return Response(
            {
                "detail": (
                    "If an account exists for that email, a password reset link has been sent."
                )
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    """Complete password reset using a single-use token and revoke refresh sessions."""

    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetConfirmRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Confirm password reset",
        auth=[],
        request=PasswordResetConfirmSerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(description="Invalid/expired token or weak password"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            token_obj = consume_email_action_token(
                raw_token=serializer.validated_data["token"],
                purpose=EmailActionToken.Purpose.RESET_PASSWORD,
            )
            user = token_obj.user
            user.set_password(serializer.validated_data["new_password"])
            user.save(update_fields=["password", "updated_at"])
            revoke_all_user_refresh_tokens(user)

        return Response(
            {"detail": "Password has been reset. You can now sign in."},
            status=status.HTTP_200_OK,
        )


class EmailChangeRequestView(APIView):
    """Request changing the authenticated user's email after verifying the new address."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [EmailChangeRateThrottle]

    @extend_schema(
        tags=["Users"],
        summary="Request verified email address change",
        request=EmailChangeRequestSerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(description="Validation error"),
            401: OpenApiResponse(description="Authentication required"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = EmailChangeRequestSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        new_email = serializer.validated_data["new_email"]

        raw_token = issue_email_action_token(
            user=request.user,
            purpose=EmailActionToken.Purpose.CHANGE_EMAIL,
            expires_in_hours=settings.EMAIL_CHANGE_TOKEN_HOURS,
            target_email=new_email,
        )
        try:
            send_email_change_verification_email(
                to_email=new_email, raw_token=raw_token
            )
        except EmailDeliveryError:
            logger.warning(
                "Email change verification delivery failed for user_id=%s",
                request.user.id,
            )

        return Response(
            {
                "detail": (
                    "A verification link has been sent to the new email address."
                )
            },
            status=status.HTTP_200_OK,
        )


class VerifyEmailChangeView(APIView):
    """Apply a pending email change after verifying ownership of the new address."""

    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetConfirmRateThrottle]

    @extend_schema(
        tags=["Auth"],
        summary="Verify pending email address change",
        auth=[],
        request=TokenOnlySerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(description="Invalid/expired token or email taken"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = TokenOnlySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            token_obj = consume_email_action_token(
                raw_token=serializer.validated_data["token"],
                purpose=EmailActionToken.Purpose.CHANGE_EMAIL,
            )
            new_email = token_obj.target_email.strip()
            if not new_email or User.objects.filter(
                email__iexact=new_email
            ).exclude(id=token_obj.user_id).exists():
                return Response(
                    {"detail": "This email address is no longer available."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user = token_obj.user
            user.email = new_email
            user.is_email_verified = True
            user.email_verified_at = timezone.now()
            user.save(
                update_fields=[
                    "email",
                    "is_email_verified",
                    "email_verified_at",
                    "updated_at",
                ]
            )
            revoke_all_user_refresh_tokens(user)

        return Response(
            {
                "detail": (
                    "Email address updated successfully. Please sign in again."
                )
            },
            status=status.HTTP_200_OK,
        )
