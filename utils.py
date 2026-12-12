"""Formatting helpers used by the GUI and exporters."""
import math
from datetime import date, datetime
from decimal import Decimal

from config.settings import CURRENCY


def format_cell(value) -> str:
    """Convert any database value to a clean display string."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        if not value.is_finite():
            return str(value)
        cleaned = Decimal("0.00") if value == 0 else value
        return f"{cleaned:,.2f}"
    if isinstance(value, float):
        if not math.isfinite(value):
            return str(value)
        cleaned = 0.0 if value == 0 else value
        return f"{cleaned:,.2f}"
    return str(value)


def money(value) -> str:
    """Format a numeric or string monetary value with the configured currency symbol."""
    if value is None:
        amount = 0.0
    elif isinstance(value, str):
        stripped = value.strip()
        amount = 0.0 if not stripped else float(stripped)
    elif isinstance(value, bool):
        raise TypeError("Money value cannot be a boolean.")
    elif isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Money value must be finite.")
        cleaned = Decimal("0.00") if value == 0 else value
        return f"{CURRENCY}{cleaned:,.2f}"
    else:
        amount = float(value)

    if not math.isfinite(amount):
        raise ValueError("Money value must be finite.")
    if amount == 0:
        amount = 0.0
    return f"{CURRENCY}{amount:,.2f}"
