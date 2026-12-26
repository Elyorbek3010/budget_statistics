# SALARYFLOW — Production Readiness Checklist (Simplified Architecture)

## Architecture
**React (Vercel Free) + Django (Render Free Web Service) + Neon PostgreSQL + Resend**.
Redis, Celery, Celery Beat, Cron Jobs, and Background Workers are **not required** and have been removed.

## 1. Required Environment Variables
### Backend (Render)
- `DJANGO_SETTINGS_MODULE=config.settings.production`
- `SECRET_KEY` (required; fails fast if unset)
- `DEBUG=False`
- `ALLOWED_HOSTS` (required; fails fast if empty)
- `DATABASE_URL` (Neon pooled URL with `sslmode=require`)
- `DIRECT_DATABASE_URL` (Neon direct URL with `sslmode=require`)
- `DB_CONNECTION_MODE=pooled` (runtime) / `direct` (migrations)
- `DB_SSL_REQUIRE=True`
- `CORS_ALLOWED_ORIGINS` & `CSRF_TRUSTED_ORIGINS` (exact Vercel origin(s))
- `JWT_REFRESH_COOKIE_SECURE=True`, `JWT_REFRESH_COOKIE_SAMESITE=None`
- `CSRF_COOKIE_SECURE=True`, `CSRF_COOKIE_SAMESITE=None`
- `SECURE_HSTS_SECONDS=300`, `SECURE_HSTS_INCLUDE_SUBDOMAINS=False`, `SECURE_HSTS_PRELOAD=False` (conservative rollout)
- `RESEND_API_KEY`, `DEFAULT_FROM_EMAIL`, `FRONTEND_BASE_URL`

### Frontend (Vercel)
- `VITE_API_BASE_URL` (`https://<render-api-host>/api/v1`)

## 2. Pre-Launch Checklist
- [ ] Dedicated production Neon PostgreSQL database created with recoverable branch/backup.
- [ ] Migrations applied using `DB_CONNECTION_MODE=direct`.
- [ ] Resend sending domain verified (SPF/DKIM DNS) and controlled test email verified.
- [ ] Render free web service & Vercel static frontend deployed and smoke-tested with a dedicated test account.
- [ ] Only after verifying the simplified deployment live, remove any old unused Render Redis instance.
