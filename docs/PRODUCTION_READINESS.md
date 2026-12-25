# SALARYFLOW — Production Readiness Checklist

## 1. Required Environment Variables

### Backend (Render)
- `DJANGO_SETTINGS_MODULE=config.settings.production`
- `SECRET_KEY` (cryptographically random; production fails fast if unset)
- `DEBUG=False`
- `ALLOWED_HOSTS` (explicit comma-separated hostnames; production fails fast if empty)
- `DATABASE_URL` (Neon pooled PostgreSQL connection with SSL)
- `DIRECT_DATABASE_URL` (Neon direct PostgreSQL connection for migrations)
- `DB_CONNECTION_MODE=pooled` (runtime) / `direct` (migrations)
- `DB_SSL_REQUIRE=True`
- `CORS_ALLOWED_ORIGINS` (exact Vercel frontend origin(s))
- `CSRF_TRUSTED_ORIGINS` (exact Vercel frontend origin(s))
- `JWT_REFRESH_COOKIE_SECURE=True`
- `JWT_REFRESH_COOKIE_SAMESITE=None`
- `CSRF_COOKIE_SECURE=True`
- `CSRF_COOKIE_SAMESITE=None`
- `SECURE_HSTS_SECONDS=31536000` (start smaller during initial rollout if preferred)
- `CELERY_BROKER_URL` & `CELERY_RESULT_BACKEND` (managed Redis URL)
- `CELERY_TASK_ALWAYS_EAGER=False`
- `RESEND_API_KEY`
- `DEFAULT_FROM_EMAIL` (address on a verified Resend sending domain)
- `FRONTEND_BASE_URL` (deployed frontend URL)

### Frontend (Vercel)
- `VITE_API_BASE_URL` (backend API URL ending with `/api/v1`)

## 2. Services & Domain Setup
- [ ] Neon PostgreSQL database created and migrations applied using `DB_CONNECTION_MODE=direct`.
- [ ] Redis broker provisioned for Celery worker & Beat.
- [ ] Exactly **one** Celery Beat scheduler instance running in production.
- [ ] Resend sending domain verified (SPF/DKIM DNS records) and API key configured.
- [ ] HTTPS enforced on both Vercel and Render with custom domains configured.

## 3. Known Non-Blocking Improvements
- Add route-level `React.lazy` code-splitting in `AppRouter.tsx` to shrink the initial JS chunk (`~1.07 MB` raw / `~308 kB` gzip).
- Add `pip-audit` to `.github/workflows/backend-ci.yml` for automated Python vulnerability scanning.
- Run `collectstatic` during backend build so WhiteNoise serves static assets without warnings.
