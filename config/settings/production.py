"""
Production settings for Waypoint Backend.
Enforces SSL/TLS redirection, secure cookie flags, HSTS, proxy SSL headers,
strict frame options, and disables DEBUG.
"""
import os
from .base import *  # noqa: F401, F403

DEBUG = False

# Allowed hosts must be explicitly specified in production via ALLOWED_HOSTS env var
ALLOWED_HOSTS_ENV = os.getenv("ALLOWED_HOSTS", "").strip()
if ALLOWED_HOSTS_ENV:
    ALLOWED_HOSTS = [h.strip() for h in ALLOWED_HOSTS_ENV.split(",") if h.strip()]
else:
    ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# Enforce secure SECRET_KEY in production
if SECRET_KEY == "django-insecure-waypoint-fallback-secret-key-change-me" or not SECRET_KEY:
    raise ValueError(
        "CRITICAL: Production deployment requires a secure, non-default SECRET_KEY environment variable."
    )

# HTTPS / SSL Security Hardening
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "True").lower() in ("true", "1", "yes")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# HTTP Strict Transport Security (HSTS)
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", 31536000))  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Secure Cookie Flags
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# Browser Security and Framing Protection
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_BROWSER_XSS_FILTER = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
