"""Transactional email service abstraction backed by Resend."""

import json
import logging
import urllib.error
import urllib.request
from urllib.parse import urlencode
from django.conf import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


class EmailDeliveryError(Exception):
    """Raised when sending a transactional email fails."""


def send_transactional_email(
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
) -> None:
    """Send a single transactional email via Resend REST API.

    Never logs API keys, raw tokens, or email links.
    """
    api_key = getattr(settings, "RESEND_API_KEY", "").strip()
    if not api_key:
        logger.warning("RESEND_API_KEY is not configured; skipping email send.")
        raise EmailDeliveryError("Email service is not configured.")

    payload = json.dumps(
        {
            "from": settings.DEFAULT_FROM_EMAIL,
            "to": [to_email],
            "subject": subject,
            "html": html_body,
            "text": text_body,
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        RESEND_API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            status_code = getattr(response, "status", 200)
            if status_code < 200 or status_code >= 300:
                logger.error("Resend API returned non-success status: %s", status_code)
                raise EmailDeliveryError("Failed to deliver transactional email.")
    except urllib.error.HTTPError as exc:
        logger.error("Resend API HTTP error: %s", exc.code)
        raise EmailDeliveryError("Failed to deliver transactional email.") from exc
    except urllib.error.URLError as exc:
        logger.error("Resend API network error.")
        raise EmailDeliveryError("Failed to deliver transactional email.") from exc


def _build_frontend_link(path: str, raw_token: str) -> str:
    base = settings.FRONTEND_BASE_URL.rstrip("/")
    query = urlencode({"token": raw_token})
    return f"{base}{path}?{query}"


def send_verification_email(*, to_email: str, raw_token: str) -> None:
    """Send an account email verification link."""
    link = _build_frontend_link("/verify-email", raw_token)
    hours = settings.EMAIL_VERIFICATION_TOKEN_HOURS
    subject = "Verify your SALARYFLOW email address"
    text_body = (
        f"Welcome to SALARYFLOW!\n\n"
        f"Please verify your email address using the link below:\n{link}\n\n"
        f"This link expires in {hours} hours. If you did not create an account, you can ignore this message."
    )
    html_body = (
        f"<p>Welcome to <strong>SALARYFLOW</strong>!</p>"
        f"<p>Please verify your email address by clicking the link below:</p>"
        f'<p><a href="{link}">Verify Email Address</a></p>'
        f"<p>This link expires in {hours} hours. If you did not create an account, you can ignore this message.</p>"
    )
    send_transactional_email(
        to_email=to_email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )


def send_password_reset_email(*, to_email: str, raw_token: str) -> None:
    """Send a password reset link."""
    link = _build_frontend_link("/reset-password", raw_token)
    hours = settings.PASSWORD_RESET_TOKEN_HOURS
    subject = "Reset your SALARYFLOW password"
    text_body = (
        f"You requested a password reset for your SALARYFLOW account.\n\n"
        f"Use the link below to set a new password:\n{link}\n\n"
        f"This link expires in {hours} hour(s). If you did not request this, you can safely ignore this email."
    )
    html_body = (
        f"<p>You requested a password reset for your <strong>SALARYFLOW</strong> account.</p>"
        f'<p><a href="{link}">Reset Password</a></p>'
        f"<p>This link expires in {hours} hour(s). If you did not request this, you can safely ignore this email.</p>"
    )
    send_transactional_email(
        to_email=to_email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )


def send_email_change_verification_email(*, to_email: str, raw_token: str) -> None:
    """Send a verification link to confirm a pending email address change."""
    link = _build_frontend_link("/verify-email-change", raw_token)
    hours = settings.EMAIL_CHANGE_TOKEN_HOURS
    subject = "Confirm your new SALARYFLOW email address"
    text_body = (
        f"A request was made to change your SALARYFLOW account email to this address.\n\n"
        f"Confirm the change using the link below:\n{link}\n\n"
        f"This link expires in {hours} hours. If you did not request this change, ignore this message."
    )
    html_body = (
        f"<p>A request was made to change your <strong>SALARYFLOW</strong> account email to this address.</p>"
        f'<p><a href="{link}">Confirm Email Change</a></p>'
        f"<p>This link expires in {hours} hours. If you did not request this change, ignore this message.</p>"
    )
    send_transactional_email(
        to_email=to_email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )
