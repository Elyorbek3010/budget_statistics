# Transactional Email Setup (Resend)

SALARYFLOW uses **Resend** (`https://api.resend.com/emails`) for:
- Registration email verification (one-time, required before login).
- Password recovery links.
- Verified email address changes.

Normal subsequent logins use only email and password and **never** send emails.

## 1. Environment Variables

Configure these values in `backend/.env` (never commit real secrets):

```env
RESEND_API_KEY=re_xxxxxxxxxxxxxxxxx
DEFAULT_FROM_EMAIL=SALARYFLOW <no-reply@your-verified-domain.example>
FRONTEND_BASE_URL=http://localhost:5173
EMAIL_VERIFICATION_TOKEN_HOURS=24
PASSWORD_RESET_TOKEN_HOURS=1
EMAIL_CHANGE_TOKEN_HOURS=24
```

## 2. Verified Sending Domain

1. Create a Resend account at https://resend.com.
2. Add your sending domain under **Domains** and configure the required SPF/DKIM DNS records.
3. Wait until the domain status is **Verified**.
4. Create an API key with sending permission and set `RESEND_API_KEY`.
5. Set `DEFAULT_FROM_EMAIL` to an address on that verified domain.
6. Set `FRONTEND_BASE_URL` to your deployed frontend URL in production (e.g., Vercel URL).

## 3. Token Security & Flows

- All tokens are generated using `secrets.token_urlsafe(32)`.
- Only the **SHA-256 hash** (`token_hash`) is stored in `users.EmailActionToken`.
- Tokens are single-use (`used_at`) and expire automatically (`expires_at`).
- Password resets and verified email changes revoke all existing JWT refresh tokens for the user.
- Resend verification and password reset request endpoints return generic messages to prevent account enumeration and are rate-limited via DRF throttles.

## 4. Local Development & Testing

Automated tests mock `apps.users.views.send_verification_email`, `send_password_reset_email`, and `send_email_change_verification_email`, so no real emails are sent during CI or unit tests.
