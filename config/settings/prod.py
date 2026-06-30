from .base import *  # noqa: F401, F403

DEBUG = False

# Render (like Heroku) terminates TLS at its proxy and forwards the original
# scheme in X-Forwarded-Proto. Without this, Django sees every request as HTTP,
# which both breaks request.scheme (wrong embed-snippet URLs) and makes
# SECURE_SSL_REDIRECT loop forever.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
