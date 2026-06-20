from pathlib import Path
import os
import subprocess
from shutil import which

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


def _homebrew_prefix(formula: str) -> str | None:
    try:
        if which("brew") is None:
            return None
        result = subprocess.run(["brew", "--prefix", formula], check=True, capture_output=True, text=True)
        return result.stdout.strip() or None
    except Exception:
        return None


gdal_prefix = _homebrew_prefix("gdal")
geos_prefix = _homebrew_prefix("geos")
proj_prefix = _homebrew_prefix("proj")
if gdal_prefix:
    os.environ.setdefault("GDAL_LIBRARY_PATH", str(Path(gdal_prefix) / "lib" / "libgdal.dylib"))
if geos_prefix:
    os.environ.setdefault("GEOS_LIBRARY_PATH", str(Path(geos_prefix) / "lib" / "libgeos_c.dylib"))
if proj_prefix:
    os.environ.setdefault("PROJ_LIBRARY_PATH", str(Path(proj_prefix) / "lib" / "libproj.dylib"))

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [host.strip() for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if host.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    "rest_framework",
    "fuel_route",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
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
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": os.environ.get("DJANGO_DATABASE_NAME", "fuel_route_api"),
        "USER": os.environ.get("DJANGO_DATABASE_USER", "postgres"),
        "PASSWORD": os.environ.get("DJANGO_DATABASE_PASSWORD", "postgres"),
        "HOST": os.environ.get("DJANGO_DATABASE_HOST", "db"),
        "PORT": os.environ.get("DJANGO_DATABASE_PORT", "5432"),
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
GDAL_LIBRARY_PATH = os.environ.get("GDAL_LIBRARY_PATH")
GEOS_LIBRARY_PATH = os.environ.get("GEOS_LIBRARY_PATH")
PROJ_LIBRARY_PATH = os.environ.get("PROJ_LIBRARY_PATH")

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
    ],
    "EXCEPTION_HANDLER": "config.exception_handler.custom_exception_handler",
}

DEFAULT_FUEL_MPG = float(os.environ.get("DEFAULT_FUEL_MPG", "10"))
DEFAULT_MAX_RANGE_MILES = float(os.environ.get("DEFAULT_MAX_RANGE_MILES", "500"))
ORS_API_KEY = os.environ.get("ORS_API_KEY", "")
ORS_BASE_URL = os.environ.get("ORS_BASE_URL", "https://api.openrouteservice.org")
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[%(levelname)s] %(asctime)s %(name)s:%(lineno)d %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {
            "level": "INFO",
            "propagate": True,
        },
        "fuel_route": {
            "level": "INFO",
            "propagate": True,
        },
        "config.exception_handler": {
            "level": "INFO",
            "propagate": True,
        },
    },
}
