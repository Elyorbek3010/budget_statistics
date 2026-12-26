"""Secure hashed single-use token lifecycle and session revocation helpers."""

import hashlib
import secrets
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from .models import EmailActionToken, User


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a raw URL-safe token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@transaction.atomic
def issue_email_action_token(
    *,
    user: User,
    purpose: str,
    expires_in_hours: int,
    target_email: str = "",
) -> str:
    """Invalidate previous unused tokens for (user, purpose) and create a new hashed token."""
    now = timezone.now()
    EmailActionToken.objects.filter(
        user=user,
        purpose=purpose,
        used_at__isnull=True,
    ).update(used_at=now)

    raw_token = secrets.token_urlsafe(32)
    EmailActionToken.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hash_token(raw_token),
        target_email=target_email,
        expires_at=now + timedelta(hours=expires_in_hours),
    )
    return raw_token


@transaction.atomic
def consume_email_action_token(
    *,
    raw_token: str,
    purpose: str,
) -> EmailActionToken:
    """Validate and atomically consume a single-use token under row-level locking."""
    cleaned = (raw_token or "").strip()
    if not cleaned:
        raise ValidationError({"token": "Invalid or expired token."})

    token_obj = (
        EmailActionToken.objects.select_for_update()
        .select_related("user")
        .filter(token_hash=hash_token(cleaned), purpose=purpose)
        .first()
    )
    now = timezone.now()
    if token_obj is None or token_obj.used_at is not None or token_obj.expires_at <= now:
        raise ValidationError({"token": "Invalid or expired token."})

    token_obj.used_at = now
    token_obj.save(update_fields=["used_at"])
    return token_obj


def revoke_all_user_refresh_tokens(user: User) -> None:
    """Blacklist all outstanding JWT refresh tokens belonging to a user."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
