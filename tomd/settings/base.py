import os
import dj_database_url
import sentry_sdk
from sentry_sdk.integrations.django import DjangoIntegration


PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_DIR = os.path.dirname(PROJECT_DIR)

env = os.environ.copy()

if "SENTRY_DSN" in env:
    sentry_sdk.init(
        dsn=os.environ["SENTRY_DSN"],
        integrations=[DjangoIntegration()],
        traces_sample_rate=0.1,
    )

if "SECRET_KEY" in env:
    SECRET_KEY = env["SECRET_KEY"]

if "ALLOWED_HOSTS" in env:
    ALLOWED_HOSTS = env["ALLOWED_HOSTS"].split(",")

CSRF_TRUSTED_ORIGINS = [
    "https://tomd.org",
    "https://www.tomd.org",
    "https://tomd.co.tomd.org"
]

INSTALLED_APPS = [
    "home",
    "blog",
    "sibford_sessions",
    "video_pages",
    "wagtail_mux",
    "wagtail.api.v3",
    "wagtail_ai",
    "wagtail.contrib.forms",
    "wagtail.contrib.redirects",
    "wagtail.contrib.settings",
    "wagtail.embeds",
    "wagtail.sites",
    "wagtail.users",
    "wagtail.snippets",
    "wagtail.documents",
    "wagtail.images",
    "wagtail.search",
    "wagtail.admin",
    "wagtail",
    "modelcluster",
    "taggit",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "wagtailmedia",
    "storages",
]

MIDDLEWARE = [
    # First, so that nothing under /api/ answers without a token
    "tomd.api_guard.APITokenRequiredMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
]

ROOT_URLCONF = "tomd.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(PROJECT_DIR, "templates")],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

WSGI_APPLICATION = "tomd.wsgi.application"

if "DATABASE_URL" in env:
    DATABASES = {"default": dj_database_url.config(conn_max_age=600)}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.path.join(BASE_DIR, "db.sqlite3"),
            # SQLite allows one writer at a time, and Wagtail's autosave and
            # preview both write in the background. Have a writer wait for
            # its turn rather than fail with "database is locked".
            "OPTIONS": {"transaction_mode": "IMMEDIATE", "timeout": 20},
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]
STATICFILES_DIRS = [os.path.join(PROJECT_DIR, "static")]

STATIC_ROOT = os.path.join(BASE_DIR, "static")
STATIC_URL = "/static/"

MEDIA_ROOT = os.path.join(BASE_DIR, "media")
MEDIA_URL = "/media/"

# Default storages (can be overridden in production.py for S3)
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# Allow CSS files with @import statements that reference non-file paths (like Tailwind v4's @import "tailwindcss")
WHITENOISE_MANIFEST_STRICT = False


# Wagtail settings
WAGTAIL_SITE_NAME = "tomd"

# Base URL to use when referring to full URLs within the Wagtail admin backend,
# e.g. in notification emails.
WAGTAILADMIN_BASE_URL = "https://tomd.org"

WAGTAILEMBEDS_RESPONSIVE_HTML = True

WAGTAIL_AI = {
    "PROVIDERS": {
        "default": {
            "provider": "openai",
            "model": "gpt-5-mini",
        },
        "vision": {
            "provider": "openai",
            "model": "gpt-5-mini",
        },
    },
    # For legacy rich text editor integration
    "BACKENDS": {
        "default": {
            "CLASS": "wagtail_ai.ai.llm.LLMBackend",
            "CONFIG": {
                # Model ID recognizable by the "LLM" library.
                "MODEL_ID": "gpt-5-mini",
            },
        },
    },
}

# Mux, for the videos of the Sibford Sessions (wagtail-mux).
MUX_TOKEN_ID = env.get("MUX_TOKEN_ID")
MUX_TOKEN_SECRET = env.get("MUX_TOKEN_SECRET")
MUX_WEBHOOK_SECRET = env.get("MUX_WEBHOOK_SECRET")
MUX_SIGNING_KEY_ID = env.get("MUX_SIGNING_KEY_ID")
MUX_SIGNING_PRIVATE_KEY = env.get("MUX_SIGNING_PRIVATE_KEY")
# The Mux environment holds older assets that have nothing to do with this
# site, so only videos uploaded here get a record. For the same reason, run
# mux_sync only with --no-import.
MUX_IMPORT_UNKNOWN_ASSETS = False

WAGTAILIMAGES_IMAGE_FORM_BASE = "wagtail_ai.forms.DescribeImageForm"
