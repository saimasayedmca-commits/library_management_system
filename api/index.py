"""Vercel Python Serverless Function entrypoint.

If DATABASE_URL / LMS_DB_HOST is configured, connects to MySQL.
Otherwise (or when LMS_DEMO_MODE=true), runs in frontend-only demo mode
with in-memory sample data so Vercel deployments work with zero DB setup.
"""
import hashlib
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_IS_VERCEL = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
_HAS_DB_ENV = bool(
    os.getenv("DATABASE_URL")
    or os.getenv("MYSQL_URL")
    or os.getenv("LMS_DATABASE_URL")
    or os.getenv("LMS_DB_HOST")
)
_DEMO_MODE = os.getenv("LMS_DEMO_MODE", "").strip().lower() in ("1", "true", "yes") or (_IS_VERCEL and not _HAS_DB_ENV)

if _DEMO_MODE:
    import frontend_demo
    frontend_demo.install_in_memory_backend()

from webapp import create_app  # noqa: E402

_overrides = {"DEMO_MODE": _DEMO_MODE}
if _DEMO_MODE and not (os.getenv("LMS_SECRET_KEY") or os.getenv("SECRET_KEY")):
    # Stable key across serverless cold starts when deployed without env vars in frontend-only mode
    _overrides["SECRET_KEY"] = hashlib.sha256(b"librarypro-frontend-only-demo").hexdigest()

app = create_app(_overrides)


class _VercelPathMiddleware:
    """Normalize PATH_INFO if Vercel forwards /api/index instead of /."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO", "")
        if path in ("/api/index", "/api/index.py"):
            environ["PATH_INFO"] = "/"
        elif path.startswith("/api/index/"):
            environ["PATH_INFO"] = path[len("/api/index"):]
        return self.wsgi_app(environ, start_response)


app.wsgi_app = _VercelPathMiddleware(app.wsgi_app)
