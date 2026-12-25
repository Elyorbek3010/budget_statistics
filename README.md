# SALARYFLOW

Multi-user personal finance and salary analytics platform (Modular Monolith).

## Architecture Overview

- **Backend**: Django 5.2 + Django REST Framework + PostgreSQL + SimpleJWT + drf-spectacular (`salaryflow/backend/`)
- **Frontend**: React + TypeScript + Vite + TanStack Query + Zustand + i18next + Recharts (`salaryflow/frontend/`)
- **Docs**: Architecture and technical documentation (`salaryflow/docs/`)

## Prerequisites

- Python 3.12+ (3.13 target)
- Node.js 20+ & npm
- PostgreSQL (or Neon PostgreSQL for production)

## Backend Setup

1. Navigate to the backend directory:
   ```powershell
   cd salaryflow/backend
   ```
2. Activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Create `.env` from `.env.example` and configure your database and secret key:
   ```powershell
   Copy-Item .env.example .env
   ```
5. Run system checks:
   ```powershell
   python manage.py check
   ```
6. Start the development server:
   ```powershell
   python manage.py runserver
   ```

> **Note:** Do not run initial migrations before the custom `User` model is finalized and ready for the target database.

## Frontend Setup

1. Navigate to the frontend directory:
   ```powershell
   cd salaryflow/frontend
   ```
2. Install dependencies:
   ```powershell
   npm install
   ```
3. Create `.env` from `.env.example`:
   ```powershell
   Copy-Item .env.example .env
   ```
4. Start the development server:
   ```powershell
   npm run dev
   ```
5. Build for production:
   ```powershell
   npm run build
   ```
