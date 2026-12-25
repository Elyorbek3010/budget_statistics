# SALARYFLOW — Architecture Notes

## System Architecture

SALARYFLOW is designed as a **modular monolith**:
- **Backend (`salaryflow/backend`)**:
  - `config/`: Django project configuration with split settings (`base.py`, `development.py`, `production.py`).
  - `apps/`: Domain-oriented Django applications (starting with `users/` for custom email-based authentication).
- **Frontend (`salaryflow/frontend`)**:
  - Feature-based React + TypeScript architecture (`src/app/`, `src/features/`, `src/shared/`, `src/store/`, `src/i18n/`).
  - Strict separation of UI components, state management (Zustand + TanStack Query), and API client (Axios).

## Supported Locales & Currencies

- **Languages**: Uzbek (`uz`), Russian (`ru`), English (`en`)
- **Currencies**: `UZS`, `USD`, `EUR`, `RUB`
- **Themes**: Light and Dark
