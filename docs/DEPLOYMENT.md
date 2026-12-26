# SALARYFLOW — Production Deployment Runbook (Simplified Architecture)

SALARYFLOW runs with **zero background infrastructure**:
- **Frontend**: Vercel Free Static Hosting (`frontend/vercel.json`)
- **Backend**: Render Free Web Service (`render.yaml` — single Django/Gunicorn service)
- **Database**: Neon PostgreSQL (dedicated production project/branch)
- **Transactional Email**: Resend (verified sending domain required before public registration)

**Redis, Celery, Celery Beat, Cron Jobs, and Background Workers are no longer required.**

> **Important**: If you previously created a Render Redis instance, **do not delete it until Task 015 is merged, deployed, and verified live.**

## 1. Environment Variables Matrix

### Backend (`salaryflow-api` on Render)

| Variable | Secret? | Value / Notes |
| --- | --- | --- |
| `PYTHON_VERSION` | No | `3.12.7` |
| `DJANGO_SETTINGS_MODULE` | No | `config.settings.production` |
| `DEBUG` | No | `False` |
| `SECRET_KEY` | **Yes** | Cryptographically random 50+ char key (production fails fast if unset) |
| `ALLOWED_HOSTS` | No | Exact backend hostname(s), comma-separated |
| `DATABASE_URL` | **Yes** | Neon **pooled** production URL (`sslmode=require`) |
| `DIRECT_DATABASE_URL` | **Yes** | Neon **direct** production URL (`sslmode=require`) for migrations |
| `DB_CONNECTION_MODE` | No | `pooled` (runtime); `preDeployCommand` overrides to `direct` |
| `DB_SSL_REQUIRE` | No | `True` |
| `CORS_ALLOWED_ORIGINS` | No | Exact Vercel frontend origin(s) |
| `CSRF_TRUSTED_ORIGINS` | No | Exact Vercel frontend origin(s) |
| `JWT_REFRESH_COOKIE_SECURE` | No | `True` |
| `JWT_REFRESH_COOKIE_SAMESITE` | No | `None` |
| `CSRF_COOKIE_SECURE` | No | `True` |
| `CSRF_COOKIE_SAMESITE` | No | `None` |
| `SECURE_HSTS_SECONDS` | No | Start conservative at `300` |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | No | Start `False` |
| `SECURE_HSTS_PRELOAD` | No | Start `False` |
| `RESEND_API_KEY` | **Yes** | Resend API key with sending permission |
| `DEFAULT_FROM_EMAIL` | No | Address on verified Resend sending domain |
| `FRONTEND_BASE_URL` | No | Production frontend URL (no trailing slash) |

### Frontend (`frontend` on Vercel)

| Variable | Secret? | Value / Notes |
| --- | --- | --- |
| `VITE_API_BASE_URL` | No | `https://<render-api-host>/api/v1` |

## 2. Deployment Notes
- **Render free web service sleep behavior**: All financial transactions are atomic PostgreSQL writes triggered directly by explicit user confirmation. Cold starts only delay the first HTTP request — they cannot lose or duplicate financial data.
- **Migrations**: `DB_CONNECTION_MODE=direct python manage.py migrate --noinput` via Render `preDeployCommand`.
- **Health check**: `GET https://<render-api-host>/api/v1/health/` → `200 OK`.
- **Vercel SPA routing**: Configured via [frontend/vercel.json](../frontend/vercel.json).
- **Resend**: Verify sending domain SPF/DKIM records before enabling public registration.

## 3. Release Promotion (`develop` → `main`)
1. Merge Task 015 PR into `develop` after `Backend Test & Checks` and `Frontend Lint, Test & Build` pass.
2. Open a release PR from `develop` → `main` for approval before live deployment.
3. After verifying the simplified deployment live, remove any old unused Render Redis instance if one exists.
