"""Custom exception types shared by the GUI and the database layer."""


class AppError(Exception):
    """Base class for all expected application errors (shown to the user)."""


class ValidationError(AppError):
    """User input failed validation."""


class BusinessRuleError(AppError):
    """An operation violates a library rule (e.g. no copies available)."""


class DatabaseError(AppError):
    """A database / connection problem."""


class AuthorizationError(AppError, PermissionError):
    """Raised when an unauthenticated or unauthorized action is attempted."""

