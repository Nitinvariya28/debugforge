"""Shared base settings for DebugForge backend."""

from __future__ import annotations

import importlib.util
import os
import ssl
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def csv_env(name: str, default: str) -> list[str]:
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-override-in-env")
DEBUG = os.environ.get("DJANGO_DEBUG", "False").lower() == "true"
ALLOWED_HOSTS = csv_env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "drf_spectacular",
    "apps.accounts",
    "apps.catalog",
    "apps.curriculum",
    "apps.progression",
    "apps.gamification",
    "apps.llmcases",
    "apps.projectbank",
    "apps.attempts",
    "apps.evaluation",
    "apps.analytics",
    "apps.adminops",
    "apps.vectorstore",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    *(["whitenoise.middleware.WhiteNoiseMiddleware"] if importlib.util.find_spec("whitenoise") else []),
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
AUTH_USER_MODEL = "accounts.User"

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
    }
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

DB_NAME = os.environ.get("DB_NAME") or os.environ.get("MYSQL_DATABASE", "debugforge")
DB_USER = os.environ.get("DB_USER") or os.environ.get("MYSQL_USER", "debugforge")
DB_PASSWORD = os.environ.get("DB_PASSWORD") or os.environ.get("MYSQL_PASSWORD", "")
DB_HOST = os.environ.get("DB_HOST") or os.environ.get("MYSQL_HOST", "127.0.0.1")
DB_PORT = os.environ.get("DB_PORT") or os.environ.get("MYSQL_PORT", "3306")

DB_OPTIONS: dict[str, object] = {
    "charset": "utf8mb4",
    "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
}
DB_SSL_CA = os.environ.get("DB_SSL_CA", "").strip()
if DB_SSL_CA:
    DB_OPTIONS["ssl"] = {"ca": DB_SSL_CA}
elif os.environ.get("DB_SSL", "").lower() == "true" or "tidbcloud.com" in DB_HOST:
    DB_OPTIONS["ssl"] = ssl.create_default_context()

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": DB_NAME,
        "USER": DB_USER,
        "PASSWORD": DB_PASSWORD,
        "HOST": DB_HOST,
        "PORT": DB_PORT,
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": DB_OPTIONS,
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local")
LOCAL_STORAGE_ROOT = Path(os.environ.get("LOCAL_STORAGE_ROOT", str(BASE_DIR / "storage")))
CONTENT_BANK_ROOT = Path(
    os.environ.get("CONTENT_BANK_ROOT", str(BASE_DIR.parent.parent / "content_bank"))
)

CORS_ALLOWED_ORIGINS = csv_env("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
CSRF_TRUSTED_ORIGINS = csv_env("CSRF_TRUSTED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
CORS_ALLOW_CREDENTIALS = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "apps.common.exceptions.api_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_RATES": {
        "login": "5/min",
        "attempt_start": "10/min",
        "draft_save": "4/min",
        "download": "5/hour",
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.environ.get("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", "15"))
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.environ.get("JWT_REFRESH_TOKEN_LIFETIME_DAYS", "7"))
    ),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}

REFRESH_COOKIE_NAME = "df_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth/"
REFRESH_COOKIE_SAMESITE = "Lax"

SPECTACULAR_SETTINGS = {
    "TITLE": "DebugForge API",
    "DESCRIPTION": "Report-based software debugging platform API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# LLM & Embedding REST APIs (zero local model installs; primary: Google Gemini Free Tier)
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "gemini")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_BASE_URL = os.environ.get(
    "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"
)
GEMINI_GENERATOR_MODEL = os.environ.get("GEMINI_GENERATOR_MODEL", "gemini-3.5-flash-lite")
GEMINI_HINT_MODEL = os.environ.get("GEMINI_HINT_MODEL", "gemini-3.5-flash-lite")
GEMINI_VALIDATOR_MODEL = os.environ.get("GEMINI_VALIDATOR_MODEL", "gemini-3.5-flash-lite")
GEMINI_JUDGE_MODEL = os.environ.get("GEMINI_JUDGE_MODEL", "gemini-3.5-flash")
GEMINI_EMBEDDING_MODEL = os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

# Optional secondary provider: Hugging Face Router / Inference Providers HTTP API
HF_TOKEN = os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_API_KEY", "")
HF_ROUTER_BASE_URL = os.environ.get("HF_ROUTER_BASE_URL", "https://router.huggingface.co/v1")
HF_EMBEDDING_URL = os.environ.get(
    "HF_EMBEDDING_URL",
    "https://router.huggingface.co/hf-inference/models/BAAI/bge-base-en-v1.5/pipeline/feature-extraction",
)
HF_GENERATOR_MODEL = os.environ.get("HF_GENERATOR_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct")
HF_VALIDATOR_MODEL = os.environ.get("HF_VALIDATOR_MODEL", "Qwen/Qwen2.5-Coder-32B-Instruct")
HF_JUDGE_MODEL = os.environ.get("HF_JUDGE_MODEL", "Qwen/Qwen2.5-Coder-32B-Instruct")
HF_HINT_MODEL = os.environ.get("HF_HINT_MODEL", "Qwen/Qwen2.5-Coder-7B-Instruct")
HF_EMBEDDING_MODEL = os.environ.get("HF_EMBEDDING_MODEL", "BAAI/bge-base-en-v1.5")

EMBEDDING_DIMENSION = int(os.environ.get("EMBEDDING_DIMENSION", "768"))
LLM_TIMEOUT_SECONDS = int(os.environ.get("LLM_TIMEOUT_SECONDS", "18"))

# Qdrant Cloud / Local REST API (zero extra packages; graceful fallback when down/unset)
QDRANT_URL = os.environ.get("QDRANT_URL", "")
QDRANT_API_KEY = os.environ.get("QDRANT_API_KEY", "")
QDRANT_COLLECTION_PREFIX = os.environ.get("QDRANT_COLLECTION_PREFIX", "debugforge")
QDRANT_TIMEOUT_SECONDS = int(os.environ.get("QDRANT_TIMEOUT_SECONDS", "5"))

# Object / File Storage (local default; zero-dependency S3 / Cloudflare R2 / MinIO HTTP REST)
S3_ENDPOINT_URL = os.environ.get("S3_ENDPOINT_URL") or os.environ.get("R2_ENDPOINT_URL", "")
S3_ACCESS_KEY_ID = os.environ.get("S3_ACCESS_KEY_ID") or os.environ.get("R2_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = (
    os.environ.get("S3_SECRET_ACCESS_KEY") or os.environ.get("R2_SECRET_ACCESS_KEY", "")
)
S3_BUCKET_NAME = (
    os.environ.get("S3_BUCKET_NAME") or os.environ.get("R2_BUCKET_NAME", "debugforge-assets")
)
S3_REGION = os.environ.get("S3_REGION", "us-east-1")
STORAGE_TIMEOUT_SECONDS = int(os.environ.get("STORAGE_TIMEOUT_SECONDS", "15"))
