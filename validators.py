"""Reusable input validation helpers. Each raises ValidationError on failure."""
import math
import re
from datetime import date

from exceptions import ValidationError

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
_PHONE_RE = re.compile(r"^[6-9][0-9]{9}$")
_ROLL_RE = re.compile(r"^[A-Za-z0-9\-/]{3,30}$")
_USER_RE = re.compile(r"^[A-Za-z0-9._-]{3,50}$")
_INT_RE = re.compile(r"^[+-]?[0-9]+$")


def _clean_text(value) -> str:
    """Normalise None or non-string input to a stripped string."""
    if value is None:
        return ""
    return str(value).strip()


def required(value: str, label: str, max_len: int = 255) -> str:
    """Validate a non-empty text value up to max_len characters."""
    cleaned = _clean_text(value)
    if not cleaned:
        raise ValidationError(f"{label} is required.")
    if len(cleaned) > max_len:
        raise ValidationError(f"{label} must be at most {max_len} characters.")
    return cleaned


def optional(value: str, label: str, max_len: int = 255) -> str:
    """Validate an optional text value up to max_len characters."""
    cleaned = _clean_text(value)
    if len(cleaned) > max_len:
        raise ValidationError(f"{label} must be at most {max_len} characters.")
    return cleaned


def isbn(value: str) -> str:
    """Validate and normalise an ISBN-10 / ISBN-13 (hyphens and spaces removed)."""
    cleaned = re.sub(r"[\s-]+", "", _clean_text(value)).upper()
    if not cleaned:
        raise ValidationError("ISBN is required.")
    if re.fullmatch(r"[0-9]{13}", cleaned) or re.fullmatch(r"[0-9]{9}[0-9X]", cleaned):
        return cleaned
    raise ValidationError("ISBN must be a valid 10-digit or 13-digit number.")


def integer(value: str, label: str, minimum: int = 0, maximum: int = 10_000_000) -> int:
    """Validate an integer within [minimum, maximum]."""
    if isinstance(value, bool):
        raise ValidationError(f"{label} must be a whole number.")
    raw = _clean_text(value)
    if not _INT_RE.fullmatch(raw):
        raise ValidationError(f"{label} must be a whole number.")
    number = int(raw)
    if number < minimum or number > maximum:
        raise ValidationError(f"{label} must be between {minimum} and {maximum}.")
    return number


def decimal_number(value: str, label: str, minimum: float = 0.0, maximum: float = 100000.0) -> float:
    """Validate a finite decimal number within [minimum, maximum], rounded to 2 decimals."""
    if isinstance(value, bool):
        raise ValidationError(f"{label} must be a number.")
    raw = _clean_text(value)
    if not raw or "_" in raw:
        raise ValidationError(f"{label} must be a number.")
    try:
        number = float(raw)
    except ValueError:
        raise ValidationError(f"{label} must be a number.") from None
    if not math.isfinite(number):
        raise ValidationError(f"{label} must be a number.")
    if number < minimum or number > maximum:
        raise ValidationError(f"{label} must be between {minimum} and {maximum}.")
    rounded = round(number, 2)
    return 0.0 if rounded == 0 else rounded


def publication_year(value: str) -> int:
    """Validate a publication year between 1000 and the current year."""
    return integer(value, "Publication year", 1000, date.today().year)


def phone(value: str) -> str:
    """Validate and normalise a 10-digit Indian mobile number (optional +91 prefix)."""
    cleaned = re.sub(r"[\s-]+", "", _clean_text(value))
    if cleaned.startswith("+91"):
        cleaned = cleaned[3:]
    if not _PHONE_RE.fullmatch(cleaned):
        raise ValidationError("Phone number must be a valid 10-digit mobile number.")
    return cleaned


def email(value: str) -> str:
    """Validate an email address up to 120 characters."""
    cleaned = _clean_text(value)
    if not cleaned:
        raise ValidationError("Email is required.")
    if len(cleaned) > 120 or not _EMAIL_RE.fullmatch(cleaned):
        raise ValidationError("Please enter a valid email address.")
    local, _, domain = cleaned.partition("@")
    if local.startswith(".") or local.endswith(".") or ".." in cleaned:
        raise ValidationError("Please enter a valid email address.")
    if any(not label or label.startswith("-") or label.endswith("-") for label in domain.split(".")):
        raise ValidationError("Please enter a valid email address.")
    return cleaned


def roll_number(value: str) -> str:
    """Validate and uppercase a student roll number (3-30 chars)."""
    cleaned = _clean_text(value).upper()
    if not _ROLL_RE.fullmatch(cleaned):
        raise ValidationError("Roll number must be 3-30 characters (letters, digits, - or /).")
    return cleaned


def username(value: str) -> str:
    """Validate a staff username (3-50 chars)."""
    cleaned = _clean_text(value)
    if not _USER_RE.fullmatch(cleaned):
        raise ValidationError("Username must be 3-50 characters (letters, digits, ., _, -).")
    return cleaned


def password_strength(value: str) -> str:
    """Validate password length (>= 8) and presence of both letters and digits."""
    if not isinstance(value, str) or len(value) < 8:
        raise ValidationError("Password must be at least 8 characters long.")
    if not (re.search(r"[A-Za-z]", value) and re.search(r"[0-9]", value)):
        raise ValidationError("Password must contain both letters and digits.")
    return value
