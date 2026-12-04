"""Development settings."""

from config.settings.base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = csv_env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")  # noqa: F405
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
