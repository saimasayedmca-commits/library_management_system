"""
Central configuration for the Library Management System.

Supports:
  - DATABASE_URL / MYSQL_URL (e.g. mysql://user:pass@host:port/dbname?ssl_mode=REQUIRED)
  - Individual LMS_DB_HOST / LMS_DB_PORT / LMS_DB_USER / LMS_DB_PASSWORD / LMS_DB_NAME env vars
  - Local .env file when python-dotenv is installed
"""
import os
import secrets
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass

IS_VERCEL = bool(os.getenv("VERCEL") or os.getenv("VERCEL_ENV"))
IS_RENDER = bool(os.getenv("RENDER") or os.getenv("RENDER_SERVICE_ID"))
IS_PRODUCTION = (
    IS_VERCEL
    or IS_RENDER
    or os.getenv("LMS_ENV", "").strip().lower() == "production"
    or os.getenv("FLASK_ENV", "").strip().lower() == "production"
)

SECRET_KEY = os.getenv("LMS_SECRET_KEY") or os.getenv("SECRET_KEY") or ""
SECRET_KEY_CONFIGURED = bool(SECRET_KEY)
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)


def _build_db_config() -> dict:
    db_url = os.getenv("DATABASE_URL") or os.getenv("MYSQL_URL") or os.getenv("LMS_DATABASE_URL")
    if db_url:
        parsed = urlparse(db_url)
        query = parse_qs(parsed.query)
        cfg = {
            "host": parsed.hostname or "localhost",
            "port": parsed.port or 3306,
            "user": unquote(parsed.username or "root"),
            "password": unquote(parsed.password or ""),
            "database": parsed.path.lstrip("/") or "library_management",
        }
        ssl_mode = (query.get("ssl-mode") or query.get("ssl_mode") or [""])[0].upper()
        ssl_ca = (query.get("ssl_ca") or query.get("sslca") or [""])[0]
        if ssl_mode in ("REQUIRED", "VERIFY_CA", "VERIFY_IDENTITY") or os.getenv("LMS_DB_SSL", "").lower() in ("1", "true", "yes", "required"):
            cfg["ssl_disabled"] = False
        if ssl_ca or os.getenv("LMS_DB_SSL_CA"):
            cfg["ssl_ca"] = ssl_ca or os.getenv("LMS_DB_SSL_CA")
            cfg["ssl_disabled"] = False
        return cfg

    cfg = {
        "host": os.getenv("LMS_DB_HOST", "localhost"),
        "port": int(os.getenv("LMS_DB_PORT", "3306")),
        "user": os.getenv("LMS_DB_USER", "root"),
        "password": os.getenv("LMS_DB_PASSWORD", "your_mysql_password"),  # <-- CHANGE THIS
        "database": os.getenv("LMS_DB_NAME", "library_management"),
    }
    if os.getenv("LMS_DB_SSL", "").lower() in ("1", "true", "yes", "required"):
        cfg["ssl_disabled"] = False
    if os.getenv("LMS_DB_SSL_CA"):
        cfg["ssl_ca"] = os.getenv("LMS_DB_SSL_CA")
        cfg["ssl_disabled"] = False
    return cfg


# --------------------------------------------------------------------------
# MySQL connection & pooling
# --------------------------------------------------------------------------
DB_CONFIG = _build_db_config()
DB_POOL_SIZE = 0 if IS_VERCEL else int(os.getenv("LMS_DB_POOL_SIZE", "5"))

# --------------------------------------------------------------------------
# Application constants
# --------------------------------------------------------------------------
APP_NAME = "Library Management System"
APP_VERSION = "2.0.0"
WINDOW_SIZE = "1380x820"
MIN_WINDOW_SIZE = (1160, 700)
CURRENCY = "\u20b9"  # Indian Rupee sign

SQL_SCRIPT = BASE_DIR / "database" / "library.sql"
EXPORT_DIR = Path("/tmp/exports") if IS_VERCEL else (BASE_DIR / "exports")

# Defaults used only if a key is missing from the `settings` table.
DEFAULT_SETTINGS = {
    "fine_per_day": "2.00",
    "loan_period_days": "14",
    "max_books_per_student": "3",
    "theme": "Light",
}

# --------------------------------------------------------------------------
# Colours: (light_mode, dark_mode) tuples understood by CustomTkinter
# --------------------------------------------------------------------------
COLORS = {
    "primary": ("#4F46E5", "#6366F1"),
    "primary_hover": ("#4338CA", "#4F46E5"),
    "primary_soft": ("#EEF2FF", "#1E1B4B"),
    "success": ("#059669", "#10B981"),
    "success_hover": ("#047857", "#059669"),
    "success_soft": ("#ECFDF5", "#064E3B"),
    "warning": ("#D97706", "#F59E0B"),
    "warning_hover": ("#B45309", "#D97706"),
    "warning_soft": ("#FFFBEB", "#451A03"),
    "danger": ("#E11D48", "#F43F5E"),
    "danger_hover": ("#BE123C", "#E11D48"),
    "danger_soft": ("#FFF1F2", "#4C0519"),
    "info": ("#0284C7", "#38BDF8"),
    "info_soft": ("#F0F9FF", "#082F49"),
    "secondary": ("#64748B", "#475569"),
    "secondary_hover": ("#475569", "#64748B"),
    "sidebar": ("#0F172A", "#090D16"),
    "sidebar_card": ("#1E293B", "#111827"),
    "sidebar_hover": ("#1E293B", "#161F30"),
    "sidebar_active": ("#4F46E5", "#4F46E5"),
    "page_bg": ("#F8FAFC", "#0B1120"),
    "card_bg": ("#FFFFFF", "#131C2E"),
    "surface": ("#F1F5F9", "#1E293B"),
    "text": ("#0F172A", "#F8FAFC"),
    "muted": ("#64748B", "#94A3B8"),
    "border": ("#E2E8F0", "#243249"),
}

FONT_FAMILY = "Segoe UI"
