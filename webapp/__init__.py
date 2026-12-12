"""Production Flask application factory for the Library Management System."""
from datetime import timedelta
import hmac
import logging
import secrets
import sys

from flask import Flask, abort, render_template, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

from config.settings import (
    APP_NAME,
    APP_VERSION,
    CURRENCY,
    IS_PRODUCTION,
    SECRET_KEY,
    SECRET_KEY_CONFIGURED,
)
from exceptions import AuthorizationError, DatabaseError
from utils import format_cell, money


def _configure_logging(app: Flask) -> None:
    if not app.logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s in %(module)s: %(message)s"))
        app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


def _csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the Flask WSGI application."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    app.config.update(
        SECRET_KEY=SECRET_KEY,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=IS_PRODUCTION,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)

    _configure_logging(app)
    if IS_PRODUCTION and not SECRET_KEY_CONFIGURED and not app.config.get("TESTING"):
        app.logger.warning("LMS_SECRET_KEY is not set; using an ephemeral secret key. Set LMS_SECRET_KEY in production.")

    from webapp.routes import bp
    app.register_blueprint(bp)

    @app.before_request
    def _verify_csrf() -> None:
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if app.config.get("WTF_CSRF_ENABLED", True) is False:
                return
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
            expected = session.get("_csrf_token", "")
            if not expected or not sent or not hmac.compare_digest(str(sent), str(expected)):
                abort(403, description="Invalid or missing CSRF token. Please reload the page and try again.")

    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "frame-ancestors 'none'"
        )
        if session.get("user") and request.endpoint != "static":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.context_processor
    def _inject_globals():
        return {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "currency": CURRENCY,
            "current_user": session.get("user"),
            "csrf_token": _csrf_token,
            "fmt_cell": format_cell,
            "fmt_money": money,
        }

    @app.errorhandler(403)
    def _forbidden(err):
        return render_template("error.html", code=403, title="Access Denied",
                               message=getattr(err, "description", "You do not have permission for this action.")), 403

    @app.errorhandler(404)
    def _not_found(_err):
        return render_template("error.html", code=404, title="Page Not Found",
                               message="The requested page could not be found."), 404

    @app.errorhandler(AuthorizationError)
    def _auth_error(err):
        return render_template("error.html", code=403, title="Authorization Required", message=str(err)), 403

    @app.errorhandler(DatabaseError)
    def _db_error(err):
        app.logger.error("DatabaseError: %s", err)
        return render_template("error.html", code=503, title="Database Unavailable",
                               message=str(err)), 503

    @app.errorhandler(500)
    def _internal_error(err):
        app.logger.exception("Unhandled error: %s", err)
        return render_template("error.html", code=500, title="Internal Server Error",
                               message="An unexpected error occurred. Check server logs for details."), 500

    return app
