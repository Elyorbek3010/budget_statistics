# SALARYFLOW — Production Deployment Runbook

This runbook describes the production deployment configuration for **SALARYFLOW** (web application only) using:
- **Database**: Neon PostgreSQL (dedicated production project/branch, never the development database)
- **Backend & Workers**: Render (`render.yaml` blueprint — Django web service, Celery worker, single Celery Beat scheduler)
- **Broker / Result Backend**: Redis (managed Redis / Render Key Value or equivalent TLS Redis)
- **Frontend**: Vercel (`frontend/vercel.json`)
- **Transactional Email**: Resend (verified sending domain required before enabling public registration)

> **Safety rules**: Never commit secrets to Git, never reuse the development database for production, never run more than **one** Celery Beat instance, and review provider pricing before provisioning any paid plan.

---

## 1. Environment Variables Matrix

### Backend Web Service (`salaryflow-api` on Render)

| Variable | Secret? | Value / Notes |
| --- | --- | --- |
| `PYTHON_VERSION` | No | `3.12.7` |
| `DJANGO_SETTINGS_MODULE` | No | `config.settings.production` |
| `DEBUG` | No | `False` |
| `SECRET_KEY` | **Yes** | Cryptographically random 50+ char key (production fails fast if unset) |
| `ALLOWED_HOSTS` | No | Exact backend hostname(s), comma-separated (production fails fast if empty) |
| `DATABASE_URL` | **Yes** | Neon **pooled** production URL (`sslmode=require`) |
| `DIRECT_DATABASE_URL` | **Yes** | Neon **direct** production URL (`sslmode=require`) for migrations |
| `DB_CONNECTION_MODE` | No | `pooled` (runtime); `preDeployCommand` overrides to `direct` |
| `DB_SSL_REQUIRE` | No | `True` |
| `CORS_ALLOWED_ORIGINS` | No | Exact Vercel frontend origin(s), e.g. `https://app.example.com` |
| `CSRF_TRUSTED_ORIGINS` | No | Exact Vercel frontend origin(s), e.g. `https://app.example.com` |
| `JWT_REFRESH_COOKIE_SECURE` | No | `True` |
| `JWT_REFRESH_COOKIE_SAMESITE` | No | `None` (required for cross-origin Vercel ↔ Render cookies) |
| `CSRF_COOKIE_SECURE` | No | `True` |
| `CSRF_COOKIE_SAMESITE` | No | `None` |
| `SECURE_HSTS_SECONDS` | No | Start conservative at `300`; raise only after HTTPS verified everywhere |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | No | Start `False`; enable only after all subdomains are HTTPS-only |
| `SECURE_HSTS_PRELOAD` | No | Start `False`; enable only when ready for browser preload submission |
| `CELERY_BROKER_URL` | **Yes** | Production Redis URL (TLS `rediss://` when supported) |
| `CELERY_RESULT_BACKEND` | **Yes** | Production Redis URL |
| `CELERY_TASK_ALWAYS_EAGER` | No | `False` |
| `RESEND_API_KEY` | **Yes** | Resend API key with sending permission |
| `DEFAULT_FROM_EMAIL` | No | Address on verified Resend sending domain |
| `FRONTEND_BASE_URL` | No | Production frontend URL (no trailing slash) |

### Celery Worker & Celery Beat (`salaryflow-celery-worker`, `salaryflow-celery-beat`)
Both use the same `PYTHON_VERSION`, `DJANGO_SETTINGS_MODULE`, `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL`, `DIRECT_DATABASE_URL`, `DB_CONNECTION_MODE=pooled`, `DB_SSL_REQUIRE=True`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, and `CELERY_TASK_ALWAYS_EAGER=False`.
- **`salaryflow-celery-beat` must always run with `numInstances: 1`.**

### Frontend (`frontend` on Vercel)

| Variable | Secret? | Value / Notes |
| --- | --- | --- |
| `VITE_API_BASE_URL` | No | Production backend API base URL ending with `/api/v1` |

Do **not** place `SECRET_KEY`, `DATABASE_URL`, `RESEND_API_KEY`, or any backend secret in Vercel environment variables.

---

## 2. Neon PostgreSQL Production Setup
1. In the **Neon Console**, create a **new dedicated production project** (or isolated production branch separate from development).
2. Create a recoverable branch/snapshot before applying migrations.
3. Copy the **pooled** connection string → `DATABASE_URL` (`sslmode=require`).
4. Copy the **direct** connection string → `DIRECT_DATABASE_URL` (`sslmode=require`).
5. Never expose either URL in logs or chat.

---

## 3. Redis & Celery Setup (Pricing Approval Required)
1. Provision a managed Redis instance (e.g., Render Key Value or Upstash Redis). **Review current plan pricing and connection limits before choosing any paid tier.**
2. Use the same Redis URL for `salaryflow-api`, `salaryflow-celery-worker`, and `salaryflow-celery-beat`.
3. Verify connectivity with `redis-cli ping` (or Python `redis.from_url(...).ping()`).
4. Start commands:
   - Worker: `celery -A config worker --loglevel=info --concurrency=1`
   - Beat (exactly 1 instance): `celery -A config beat --loglevel=info`

---

## 4. Render Backend Setup
1. Connect GitHub repository `Elyorbek3010/budget_statistics` in the **Render Dashboard**.
2. Deploy using the root [render.yaml](../render.yaml) blueprint or create the 3 services manually:
   - **Web service** (`rootDir: backend`, build: `pip install -r requirements.txt && python manage.py collectstatic --noinput`, pre-deploy: `DB_CONNECTION_MODE=direct python manage.py migrate --noinput`, start: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`, health check: `/api/v1/health/`).
   - **Celery worker** (`rootDir: backend`, build: `pip install -r requirements.txt`, start: `celery -A config worker --loglevel=info --concurrency=1`).
   - **Celery Beat** (`rootDir: backend`, build: `pip install -r requirements.txt`, start: `celery -A config beat --loglevel=info`, **1 instance only**).
3. Populate all `sync: false` secrets in Render **Environment**.
4. Verify plan costs before activating Render background workers.

---

## 5. Vercel Frontend Setup
1. Import `Elyorbek3010/budget_statistics` in the **Vercel Dashboard**.
2. Settings:
   - **Root Directory**: `frontend`
   - **Framework Preset**: `Vite`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
3. Add `VITE_API_BASE_URL` pointing to `https://<render-api-host>/api/v1`.
4. [frontend/vercel.json](../frontend/vercel.json) configures SPA rewrites (`/(.*) -> /index.html`) so direct navigation and refreshes work on all routes.

---

## 6. Resend Email Setup
1. Create an account at https://resend.com.
2. Under **Domains**, add your sending domain and configure the **SPF / DKIM DNS records** provided by Resend (do not modify DNS without approval).
3. Wait until domain status is **Verified**.
4. Create an API key with sending permission → set `RESEND_API_KEY` on Render.
5. Set `DEFAULT_FROM_EMAIL` to an address on that verified domain.
6. Set `FRONTEND_BASE_URL` to your exact Vercel production URL.
7. Run a controlled test (registration verification, password reset, email change) with a dedicated test inbox before opening public registration.

---

## 7. Production Migration, Health Checks & Rollback

### Migrations
- Executed automatically via Render `preDeployCommand`:
  `DB_CONNECTION_MODE=direct python manage.py migrate --noinput`
- Always confirm a Neon backup/branch exists prior to schema migrations.

### Health Checks
- Backend: `GET https://<render-api-host>/api/v1/health/` → `200 OK`
- Frontend: `GET https://<vercel-app-host>/login` → `200 OK` (and direct refresh on `/wallet`, `/transactions`, `/notifications`).

### Rollback
- **Application rollback**: Revert to the previous deploy in Render / Vercel dashboards.
- **Database rollback**: Restore from the pre-migration Neon branch/point-in-time snapshot; never run destructive `flush`/`drop` commands on production.

---

## 8. Smoke Test Checklist (Dedicated Test Account Only)
1. Register → confirm verification email arrives via Resend and unverified login is blocked (`401`).
2. Verify email → confirm login succeeds, `HttpOnly` `Secure` refresh cookie is set, and CSRF protection is enforced.
3. Refresh token & logout flows succeed; logout clears cookie and blacklists token.
4. Password recovery email arrives; token is single-use and revokes prior sessions.
5. Wallet, transactions, categories, analytics, budgets, savings goals, recurring rules, and notifications load cleanly with strict currency & user isolation.
6. Confirm Uzbek, Russian, and English translations, light/dark themes, and mobile/tablet/desktop browser layouts.

---

## 9. Release Promotion (`develop` → `main`)
1. Merge Task 014 feature PR into `develop` after both CI checks pass (`Backend Test & Checks`, `Frontend Lint, Test & Build`).
2. Review full `develop` branch and open a release PR from `develop` → `main`.
3. Obtain explicit approval before merging into `main` or activating live production deployment.
