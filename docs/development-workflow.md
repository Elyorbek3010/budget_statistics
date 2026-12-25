# SALARYFLOW — Development Workflow

## Branch Strategy

- **`main`**: Production-ready, stable code. Every commit on `main` must pass all backend and frontend checks and tests. Direct pushes to `main` are prohibited once the team workflow is active; changes enter `main` only via reviewed Pull Requests from `develop` (or urgent hotfix branches).
- **`develop`**: Active integration branch for completed features. All feature branches are created from `develop` and merged back into `develop`.
- **`feature/*`**: Short-lived branches for individual implementation tasks (e.g., `feature/wallets-api`, `feature/expense-tracking`, `feature/budget-analytics`).

## Feature Branch Naming

Use lowercase kebab-case with a clear prefix:

- `feature/<short-description>` — new capabilities or task implementations
- `fix/<short-description>` — bug fixes targeting `develop`
- `hotfix/<short-description>` — urgent production fixes branched from `main` and merged back into both `main` and `develop`

## Pull Request Procedure

1. Branch off the latest `develop`:
   ```powershell
   git checkout develop
   git pull origin develop
   git checkout -b feature/<task-name>
   ```
2. Implement the task with clean, modular commits and preserve `.gitignore` exclusions (never commit `.env`, `.venv/`, `node_modules/`, `dist/`, or credentials).
3. Run all required verification checks locally before opening a PR.
4. Open a Pull Request into `develop` with a concise summary of changes, API/schema impacts, and test results.
5. Merge after review and passing checks, then delete the merged `feature/*` branch.

## Testing Requirements

### Backend (`salaryflow/backend/`)
- `python manage.py check`
- `python manage.py makemigrations --check --dry-run` (with `DB_CONNECTION_MODE=direct`)
- `python manage.py test` (runs against Neon direct connection without persistent pooling)

### Frontend (`salaryflow/frontend/`)
- `npm run lint` (`oxlint` — 0 errors/warnings)
- `npm run build` (`tsc -b && vite build` — strict TypeScript compilation)
- `npm test` (`vitest run` — all unit/integration tests passing)

## Production Deployment Policy

- **Backend**: Deployed on Render from `main` using `config.settings.production` (`DEBUG=False`, `DATABASE_URL` pooled Neon connection, `DIRECT_DATABASE_URL` for migrations, `SECRET_KEY`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `Secure` + `SameSite=None` cookies).
- **Frontend**: Deployed on Vercel from `main` with `VITE_API_BASE_URL` pointing to the production API.
- **Database**: Neon PostgreSQL. All schema migrations are applied via `DB_CONNECTION_MODE=direct` prior to or during release.
