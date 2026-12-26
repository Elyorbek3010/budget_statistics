"""Base settings for SALARYFLOW."""

import os
import sys
from datetime import timedelta
from pathlib import Path
import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()

ALLOWED_HOSTS: list[str] = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
]

LOCAL_APPS = [
    "apps.users",
    "apps.wallets",
    "apps.categories",
    "apps.transactions",
    "apps.analytics",
    "apps.budgets",
    "apps.savings",
    "apps.recurring",
    "apps.notifications",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DIRECT_DATABASE_URL = os.getenv("DIRECT_DATABASE_URL", "").strip()
DB_CONNECTION_MODE = os.getenv("DB_CONNECTION_MODE", "pooled").strip().lower()
DB_SSL_REQUIRE = os.getenv("DB_SSL_REQUIRE", "False").lower() == "true"
DB_CONNECT_TIMEOUT = int(os.getenv("DB_CONNECT_TIMEOUT", "10"))
IS_TESTING = "test" in sys.argv

if DB_CONNECTION_MODE not in {"pooled", "direct"}:
    raise ImproperlyConfigured(
        "DB_CONNECTION_MODE must be either 'pooled' or 'direct'."
    )

# Automated tests require a direct connection without persistent pooling
effective_mode = "direct" if (IS_TESTING and DIRECT_DATABASE_URL) else DB_CONNECTION_MODE

if effective_mode == "direct":
    if not DIRECT_DATABASE_URL:
        raise ImproperlyConfigured(
            "DIRECT_DATABASE_URL must be set when DB_CONNECTION_MODE=direct."
        )
    selected_db_url = DIRECT_DATABASE_URL
    conn_max_age = 0 if IS_TESTING else 600
else:
    selected_db_url = DATABASE_URL
    conn_max_age = 600

if selected_db_url:
    DATABASES = {
        "default": dj_database_url.parse(
            selected_db_url,
            conn_max_age=conn_max_age,
            conn_health_checks=not IS_TESTING,
            ssl_require=DB_SSL_REQUIRE,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "salaryflow"),
            "USER": os.getenv("DB_USER", ""),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", "5432"),
            "CONN_MAX_AGE": conn_max_age,
            "CONN_HEALTH_CHECKS": not IS_TESTING,
        }
    }

DATABASES["default"].setdefault("OPTIONS", {})
DATABASES["default"]["OPTIONS"].setdefault("connect_timeout", DB_CONNECT_TIMEOUT)
if DB_SSL_REQUIRE:
    DATABASES["default"]["OPTIONS"].setdefault("sslmode", "require")

if effective_mode == "pooled":
    # Required for PgBouncer / Neon transaction pooling
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "auth_register": os.getenv("THROTTLE_AUTH_REGISTER", "10/hour"),
        "auth_login": os.getenv("THROTTLE_AUTH_LOGIN", "10/minute"),
        "auth_refresh": os.getenv("THROTTLE_AUTH_REFRESH", "30/minute"),
        "auth_resend_verification": os.getenv(
            "THROTTLE_AUTH_RESEND_VERIFICATION", "5/hour"
        ),
        "auth_password_reset_request": os.getenv(
            "THROTTLE_AUTH_PASSWORD_RESET_REQUEST", "5/hour"
        ),
        "auth_password_reset_confirm": os.getenv(
            "THROTTLE_AUTH_PASSWORD_RESET_CONFIRM", "10/hour"
        ),
        "auth_email_change": os.getenv("THROTTLE_AUTH_EMAIL_CHANGE", "5/hour"),
    },
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", "15"))
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_LIFETIME_DAYS", "7"))
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

JWT_REFRESH_COOKIE_NAME = os.getenv(
    "JWT_REFRESH_COOKIE_NAME", "salaryflow_refresh"
)
JWT_REFRESH_COOKIE_PATH = "/api/v1/auth/"
JWT_REFRESH_COOKIE_SECURE = (
    os.getenv("JWT_REFRESH_COOKIE_SECURE", "False").lower() == "true"
)
JWT_REFRESH_COOKIE_SAMESITE = os.getenv("JWT_REFRESH_COOKIE_SAMESITE", "Lax")

CSRF_COOKIE_HTTPONLY = False
CSRF_COOKIE_SAMESITE = os.getenv("CSRF_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_SECURE = (
    os.getenv("CSRF_COOKIE_SECURE", "False").lower() == "true"
)
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

SPECTACULAR_SETTINGS = {
    "TITLE": "SALARYFLOW API",
    "DESCRIPTION": "Multi-user personal finance and salary analytics platform API.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# Celery & Redis
CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")
CELERY_TASK_ALWAYS_EAGER = (
    os.getenv("CELERY_TASK_ALWAYS_EAGER", "False").lower() == "true"
)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_ENABLE_UTC = True
CELERY_BEAT_SCHEDULE = {
    "process-due-recurring-rules": {
        "task": "apps.recurring.tasks.process_due_recurring_rules_task",
        "schedule": 60.0,
    },
}

# Transactional Email (Resend)
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", "SALARYFLOW <no-reply@example.com>"
)
FRONTEND_BASE_URL = os.getenv(
    "FRONTEND_BASE_URL", "http://localhost:5173"
).rstrip("/")
EMAIL_VERIFICATION_TOKEN_HOURS = int(
    os.getenv("EMAIL_VERIFICATION_TOKEN_HOURS", "24")
)
PASSWORD_RESET_TOKEN_HOURS = int(
    os.getenv("PASSWORD_RESET_TOKEN_HOURS", "1")
)
EMAIL_CHANGE_TOKEN_HOURS = int(os.getenv("EMAIL_CHANGE_TOKEN_HOURS", "24"))
