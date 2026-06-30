from .base import *  # noqa: F401, F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# WhiteNoise is not needed in dev (Django serves statics via runserver).
# Removing it avoids the "No directory at: .../staticfiles/" startup warning.
MIDDLEWARE = [m for m in MIDDLEWARE if "whitenoise" not in m]

# No collectstatic needed in dev
STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}
