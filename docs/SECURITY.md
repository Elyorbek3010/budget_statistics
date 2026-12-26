# SALARYFLOW — Security Audit Report (Task 013)

## 1. Areas Audited
- Authentication & session security (registration, email verification, login, JWT rotation/blacklisting, logout, password change/recovery, email change, CSRF, HttpOnly cookies).
- User data isolation across wallets, transactions, categories, analytics, budgets, savings goals, recurring rules, and notifications.
- Financial integrity (Decimal precision, currency separation, opening-balance immutability, row-level locking, recurring idempotency).
- Production settings, security headers, CORS, CSRF trusted origins, SSL enforcement.
- Secret hygiene and dependency vulnerabilities.

## 2. Findings & Severity

| Severity | Finding | Status |
| --- | --- | --- |
| Critical | None discovered. | N/A |
| High | None discovered. | N/A |
| Medium | `config/settings/production.py` did not set `SECURE_HSTS_SECONDS`, `SECURE_REFERRER_POLICY`, `X_FRAME_OPTIONS`, or fail fast on empty `ALLOWED_HOSTS`. | Fixed in Task 013. |
| Medium | `VerifyEmailView` and `VerifyEmailChangeView` lacked explicit DRF rate-limit throttles. | Fixed in Task 013 (`PasswordResetConfirmRateThrottle`). |
| Low | `apps/users/admin.py` did not display `is_email_verified`/`email_verified_at` or expose read-only `EmailActionToken` audit records. | Fixed in Task 013. |
| Low | 4 `drf_spectacular.W001` schema-generation warnings on `get_queryset()` across `notifications`, `recurring`, and `transactions`. | Fixed in Task 013 (`swagger_fake_view` guards). |
| Low | `pip-audit` / `bandit` are not installed in the local Python `.venv`. | Documented as a manual CI/ops enhancement. |

## 3. Security Controls Verified
- Passwords hashed via Django's password hashers; never returned in API responses.
- Verification, password reset, and email-change tokens are generated with `secrets.token_urlsafe(32)`, stored only as SHA-256 hashes (`token_hash`), single-use (`used_at`), and expiring (`expires_at`).
- Unverified users cannot log in or refresh JWT tokens.
- Browser refresh tokens are stored only in `HttpOnly`, `Secure` (production) cookies; access tokens remain in memory.
- CSRF enforcement is verified for cookie-authenticated browser auth endpoints while preserving `X-Client-Type: mobile` JSON-token compatibility.
- Cross-user IDOR isolation is enforced via user-scoped querysets on every financial and notification endpoint.
- No secrets or `.env` files are tracked in Git (`git ls-files` and `git grep` verified).
- `npm audit --omit=dev` reported **0 vulnerabilities**.
