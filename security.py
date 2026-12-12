"""Password hashing (PBKDF2-HMAC-SHA256) and the logged-in session holder."""
import hashlib
import hmac
import os

from exceptions import AuthorizationError

_ITERATIONS = 200_000
_ALGORITHM = "pbkdf2_sha256"


def hash_password(password: str) -> str:
    """Return 'pbkdf2_sha256$iterations$salt_hex$hash_hex' for a password."""
    if not isinstance(password, str):
        raise TypeError("Password must be a string.")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"{_ALGORITHM}${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time check of a password against a stored hash string."""
    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False
    try:
        algorithm, iterations_str, salt_hex, hash_hex = stored_hash.split("$")
        if algorithm != _ALGORITHM:
            return False
        iterations = int(iterations_str)
        if iterations <= 0:
            return False
        if not salt_hex or not hash_hex or any(c.isspace() for c in salt_hex + hash_hex):
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        if not salt or not expected:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations
        )
        return hmac.compare_digest(digest, expected)
    except (ValueError, TypeError):
        return False


class Session:
    """Holds the authenticated user for the lifetime of a login."""

    _user: dict | None = None

    @classmethod
    def login(cls, user: dict) -> None:
        """Store the authenticated user record in the active session."""
        if not isinstance(user, dict) or "user_id" not in user:
            raise ValueError("User session payload must be a dict containing 'user_id'.")
        cls._user = dict(user)

    @classmethod
    def logout(cls) -> None:
        """Clear the active user session."""
        cls._user = None

    @classmethod
    def is_authenticated(cls) -> bool:
        """Return True if a user is currently logged in."""
        return cls._user is not None

    @classmethod
    def user(cls) -> dict:
        """Return the logged-in user dict or raise AuthorizationError."""
        if cls._user is None:
            raise AuthorizationError("Not logged in.")
        return cls._user

    @classmethod
    def user_id(cls) -> int:
        """Return the logged-in user's ID or raise AuthorizationError."""
        return cls.user()["user_id"]

    @classmethod
    def role(cls) -> str | None:
        """Return the logged-in user's role, or None if not logged in."""
        return cls._user.get("role") if cls._user is not None else None

    @classmethod
    def has_role(cls, *roles: str) -> bool:
        """Return True if the logged-in user has one of the given roles."""
        return cls.role() in roles

    @classmethod
    def is_admin(cls) -> bool:
        """Return True if the logged-in user has the 'Admin' role."""
        return cls.role() == "Admin"

    @classmethod
    def require_admin(cls) -> None:
        """Ensure an Admin user is logged in, otherwise raise AuthorizationError."""
        if cls._user is None:
            raise AuthorizationError("Not logged in.")
        if not cls.is_admin():
            raise AuthorizationError("Admin privileges required.")
