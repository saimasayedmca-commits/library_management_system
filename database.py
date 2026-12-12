"""
Database layer for the Library Management System.

Everything that touches MySQL lives in this file so the GUI modules never
contain SQL. All queries are parameterised (no string-formatted user input),
and book issue / return run inside real transactions with row locks
(SELECT ... FOR UPDATE) so quantities can never become inconsistent.
"""
from __future__ import annotations

import calendar
import re
import threading
import time
from contextlib import contextmanager
from datetime import date
from decimal import Decimal

import mysql.connector
from mysql.connector import Error, IntegrityError, errorcode, pooling

from config.settings import DB_CONFIG, DB_POOL_SIZE, DEFAULT_SETTINGS
from exceptions import BusinessRuleError, DatabaseError
from security import hash_password, verify_password


def like(term: str) -> str:
    """Build a safe LIKE pattern (escapes % _ and backslash in the term)."""
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# ============================================================================
# Connection handling
# ============================================================================
class Database:
    """Low-level connection, pooling, cursor and transaction helpers."""

    _pool = None
    _pool_lock = threading.Lock()

    @staticmethod
    def _explain_connect_error(exc: Error) -> str:
        if exc.errno == errorcode.ER_ACCESS_DENIED_ERROR:
            return ("MySQL rejected the username or password.\n"
                    "Open config/settings.py and set the correct DB_CONFIG user/password.")
        if exc.errno == errorcode.ER_BAD_DB_ERROR:
            return ("The database 'library_management' does not exist.\n"
                    "Run database/library.sql first (see README step 3).")
        if exc.errno in (2003, 2002, 2005):
            return ("Cannot reach the MySQL server.\n"
                    "Make sure MySQL is running and the host/port in config/settings.py are correct.")
        return f"Could not connect to MySQL: {exc.msg}"

    @staticmethod
    def _friendly_integrity(exc: Error) -> str:
        msg = (exc.msg or "").lower()
        if exc.errno == errorcode.ER_DUP_ENTRY:
            if "isbn" in msg:
                return "A book with this ISBN already exists."
            if "roll" in msg:
                return "A student with this roll number already exists."
            if "categories" in msg or "category" in msg:
                return "This category already exists."
            if "username" in msg:
                return "This username already exists."
            if "uq_returns_issue" in msg or "returns" in msg:
                return "A return record for this issue already exists."
            if "uq_fines_return" in msg or "fines" in msg:
                return "A fine record for this return already exists."
            return "Duplicate entry: this record already exists."
        if exc.errno in (errorcode.ER_ROW_IS_REFERENCED_2, errorcode.ER_ROW_IS_REFERENCED):
            return "This record is used by other records and cannot be deleted."
        if exc.errno in (errorcode.ER_NO_REFERENCED_ROW_2, errorcode.ER_NO_REFERENCED_ROW):
            return "A related record (category, student, book, issue, return, or staff user) was not found."
        return f"Data integrity error: {exc.msg}"

    @classmethod
    def _get_pool(cls):
        if cls._pool is None:
            with cls._pool_lock:
                if cls._pool is None:
                    cls._pool = pooling.MySQLConnectionPool(
                        pool_name="lms_pool",
                        pool_size=DB_POOL_SIZE,
                        pool_reset_session=True,
                        connection_timeout=5,
                        charset="utf8mb4",
                        **DB_CONFIG,
                    )
        return cls._pool

    @classmethod
    def connect(cls, with_database: bool = True):
        if with_database and DB_POOL_SIZE > 0:
            try:
                return cls._get_pool().get_connection()
            except Error as exc:
                cls._pool = None
                raise DatabaseError(cls._explain_connect_error(exc)) from exc
        config = dict(DB_CONFIG)
        if not with_database:
            config.pop("database", None)
        try:
            return mysql.connector.connect(connection_timeout=5, charset="utf8mb4", **config)
        except Error as exc:
            raise DatabaseError(cls._explain_connect_error(exc)) from exc

    @classmethod
    def health_check(cls) -> dict:
        """Return database connectivity status and latency for /health endpoints."""
        start = time.monotonic()
        try:
            cls.test_connection()
            return {"ok": True, "latency_ms": round((time.monotonic() - start) * 1000, 1)}
        except DatabaseError as exc:
            return {
                "ok": False,
                "latency_ms": round((time.monotonic() - start) * 1000, 1),
                "error": str(exc).splitlines()[0],
            }

    @classmethod
    @contextmanager
    def cursor(cls, write: bool = False):
        """
        Yield a dict cursor. If `write` is True the transaction is committed
        on success; ANY exception rolls everything back (this is what makes
        issue/return operations atomic).
        """
        conn = cls.connect()
        cur = conn.cursor(dictionary=True, buffered=True)
        try:
            yield cur
            if write:
                conn.commit()
        except IntegrityError as exc:
            conn.rollback()
            raise BusinessRuleError(cls._friendly_integrity(exc)) from exc
        except Error as exc:
            conn.rollback()
            if exc.errno == 3819:  # CHECK constraint violated
                raise BusinessRuleError("The values entered violate a database rule (check quantities, dates, or ranges).") from exc
            raise DatabaseError(f"Database error: {exc.msg}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
            conn.close()

    # ---- convenience wrappers ------------------------------------------
    @classmethod
    def fetch_all(cls, sql: str, params: tuple = ()) -> list[dict]:
        with cls.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    @classmethod
    def fetch_one(cls, sql: str, params: tuple = ()) -> dict | None:
        with cls.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    @classmethod
    def execute(cls, sql: str, params: tuple = ()) -> int:
        """Run one write statement; returns lastrowid (or rowcount if no id)."""
        with cls.cursor(write=True) as cur:
            cur.execute(sql, params)
            return cur.lastrowid or cur.rowcount

    @classmethod
    def fetch_table(cls, sql: str, params: tuple = ()):
        """Return (column_names, rows_as_lists) - used by reports/exports."""
        with cls.cursor() as cur:
            cur.execute(sql, params)
            columns = list(cur.column_names)
            rows = [[row[c] for c in columns] for row in cur.fetchall()]
            return columns, rows

    @classmethod
    def test_connection(cls) -> None:
        """Raise DatabaseError with a helpful message if DB or tables are missing."""
        try:
            cls.fetch_one("SELECT 1 FROM users LIMIT 1")
        except DatabaseError as exc:
            if "doesn't exist" in str(exc):
                raise DatabaseError("The database tables are missing.\n"
                                    "Run database/library.sql first (see README step 3).") from exc
            raise

    @classmethod
    def run_script(cls, path) -> int:
        """Execute a .sql file (used by setup_database.py). Returns statement count."""
        with open(path, encoding="utf-8") as handle:
            lines = [ln for ln in handle.read().splitlines() if not ln.strip().startswith("--")]
        statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]
        conn = cls.connect(with_database=False)
        try:
            cur = conn.cursor()
            for statement in statements:
                cur.execute(statement)
            conn.commit()
            return len(statements)
        except Error as exc:
            conn.rollback()
            raise DatabaseError(f"SQL script failed: {exc.msg}") from exc
        finally:
            conn.close()


# ============================================================================
# Settings
# ============================================================================
class SettingsRepo:
    @staticmethod
    def get_all() -> dict:
        rows = Database.fetch_all("SELECT setting_key, setting_value FROM settings")
        data = dict(DEFAULT_SETTINGS)
        data.update({r["setting_key"]: r["setting_value"] for r in rows})
        return data

    @staticmethod
    def get(key: str, default: str | None = None) -> str | None:
        clean_key = (key or "").strip()
        if not clean_key:
            raise BusinessRuleError("Setting key cannot be empty.")
        row = Database.fetch_one(
            "SELECT setting_value FROM settings WHERE setting_key = %s",
            (clean_key,),
        )
        if row is not None:
            return row["setting_value"]
        return DEFAULT_SETTINGS.get(clean_key, default)

    @staticmethod
    def set(key: str, value) -> None:
        SettingsRepo.set_many({key: value})

    @staticmethod
    def set_many(values: dict) -> None:
        if not values:
            return
        cleaned: list[tuple[str, str]] = []
        for key, value in values.items():
            clean_key = (str(key) if key is not None else "").strip()
            clean_val = "" if value is None else str(value)
            if not clean_key or len(clean_key) > 50:
                raise BusinessRuleError("Setting key must be 1 to 50 characters.")
            if len(clean_val) > 100:
                raise BusinessRuleError(f"Value for '{clean_key}' must be at most 100 characters.")
            cleaned.append((clean_key, clean_val))
        with Database.cursor(write=True) as cur:
            for clean_key, clean_val in cleaned:
                cur.execute(
                    "INSERT INTO settings (setting_key, setting_value) VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE setting_value = %s",
                    (clean_key, clean_val, clean_val),
                )

    @staticmethod
    def delete(key: str) -> None:
        clean_key = (key or "").strip()
        if not clean_key:
            raise BusinessRuleError("Setting key cannot be empty.")
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT setting_key FROM settings WHERE setting_key = %s FOR UPDATE", (clean_key,))
            if not cur.fetchone():
                raise BusinessRuleError(f"Setting '{clean_key}' does not exist.")
            cur.execute("DELETE FROM settings WHERE setting_key = %s", (clean_key,))

    @staticmethod
    def fine_per_day() -> Decimal:
        return Decimal(SettingsRepo.get_all()["fine_per_day"])

    @staticmethod
    def loan_period_days() -> int:
        return int(SettingsRepo.get_all()["loan_period_days"])

    @staticmethod
    def max_books_per_student() -> int:
        return int(SettingsRepo.get_all()["max_books_per_student"])


# ============================================================================
# Users / authentication
# ============================================================================
class UserRepo:
    _VALID_ROLES = ("Admin", "Librarian")
    _SELECT = (
        "SELECT u.user_id, u.username, u.full_name, u.role, u.created_at, "
        "(SELECT COUNT(*) FROM issue_records ir WHERE ir.issued_by = u.user_id) AS issued_count, "
        "(SELECT COUNT(*) FROM `returns` r WHERE r.processed_by = u.user_id) AS returns_count, "
        "(SELECT COUNT(*) FROM fines f WHERE f.collected_by = u.user_id) AS fines_count "
        "FROM users u"
    )

    @staticmethod
    def authenticate(username: str, password: str) -> dict | None:
        user = Database.fetch_one(
            "SELECT user_id, username, password_hash, full_name, role FROM users WHERE username = %s",
            (username.strip(),),
        )
        if user and verify_password(password, user["password_hash"]):
            user.pop("password_hash")
            return user
        return None

    @classmethod
    def list(cls, term: str | None = None) -> list[dict]:
        sql, params = cls._SELECT, ()
        if term and term.strip():
            p = like(term)
            sql += " WHERE u.username LIKE %s OR u.full_name LIKE %s OR u.role LIKE %s"
            params = (p, p, p)
        return Database.fetch_all(sql + " ORDER BY u.user_id ASC", params)

    @classmethod
    def get_by_id(cls, user_id: int) -> dict | None:
        return Database.fetch_one(cls._SELECT + " WHERE u.user_id = %s", (user_id,))

    @classmethod
    def add(cls, data: dict) -> int:
        username = (data["username"] or "").strip()
        full_name = (data["full_name"] or "").strip()
        role = data["role"]
        if not username or not full_name:
            raise BusinessRuleError("Username and full name are required.")
        if role not in cls._VALID_ROLES:
            raise BusinessRuleError("Role must be Admin or Librarian.")
        return Database.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (%s, %s, %s, %s)",
            (username, hash_password(data["password"]), full_name, role),
        )

    @classmethod
    def update(cls, user_id: int, data: dict) -> None:
        username = (data["username"] or "").strip()
        full_name = (data["full_name"] or "").strip()
        role = data["role"]
        if not username or not full_name:
            raise BusinessRuleError("Username and full name are required.")
        if role not in cls._VALID_ROLES:
            raise BusinessRuleError("Role must be Admin or Librarian.")
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT role FROM users WHERE user_id = %s FOR UPDATE", (user_id,))
            current = cur.fetchone()
            if not current:
                raise BusinessRuleError("This user no longer exists.")
            if current["role"] == "Admin" and role != "Admin":
                cur.execute("SELECT user_id FROM users WHERE role = 'Admin' FOR UPDATE")
                if len(cur.fetchall()) <= 1:
                    raise BusinessRuleError("Cannot demote the last remaining Admin account.")
            cur.execute(
                "UPDATE users SET username = %s, full_name = %s, role = %s WHERE user_id = %s",
                (username, full_name, role, user_id),
            )

    @staticmethod
    def reset_password(user_id: int, new_password: str) -> None:
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT user_id FROM users WHERE user_id = %s FOR UPDATE", (user_id,))
            if not cur.fetchone():
                raise BusinessRuleError("This user no longer exists.")
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE user_id = %s",
                (hash_password(new_password), user_id),
            )

    @staticmethod
    def delete(user_id: int, current_user_id: int) -> None:
        if current_user_id is not None and user_id == current_user_id:
            raise BusinessRuleError("You cannot delete the currently signed-in account.")
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT role FROM users WHERE user_id = %s FOR UPDATE", (user_id,))
            target = cur.fetchone()
            if not target:
                raise BusinessRuleError("This user no longer exists.")
            if target["role"] == "Admin":
                cur.execute("SELECT user_id FROM users WHERE role = 'Admin' FOR UPDATE")
                if len(cur.fetchall()) <= 1:
                    raise BusinessRuleError("Cannot delete the last remaining Admin account.")
            cur.execute("SELECT COUNT(*) AS n FROM issue_records WHERE issued_by = %s FOR UPDATE", (user_id,))
            issued_count = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM `returns` WHERE processed_by = %s FOR UPDATE", (user_id,))
            returns_count = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM fines WHERE collected_by = %s FOR UPDATE", (user_id,))
            fines_count = cur.fetchone()["n"]
            if issued_count or returns_count or fines_count:
                parts = []
                if issued_count:
                    parts.append(f"{issued_count} book issue(s)")
                if returns_count:
                    parts.append(f"{returns_count} return(s)")
                if fines_count:
                    parts.append(f"{fines_count} fine collection(s)")
                raise BusinessRuleError(
                    "This staff account is referenced by audit records ("
                    + ", ".join(parts)
                    + ") and cannot be deleted."
                )
            cur.execute("DELETE FROM users WHERE user_id = %s", (user_id,))

    @staticmethod
    def change_password(user_id: int, current_password: str, new_password: str) -> None:
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT password_hash FROM users WHERE user_id = %s FOR UPDATE", (user_id,))
            row = cur.fetchone()
            if not row:
                raise BusinessRuleError("This user no longer exists.")
            if not verify_password(current_password, row["password_hash"]):
                raise BusinessRuleError("The current password is incorrect.")
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE user_id = %s",
                (hash_password(new_password), user_id),
            )


# ============================================================================
# Categories
# ============================================================================
class CategoryRepo:
    _SELECT = (
        "SELECT c.category_id, c.category_name, COUNT(b.book_id) AS book_count "
        "FROM categories c LEFT JOIN books b ON b.category_id = c.category_id"
    )

    @classmethod
    def all(cls) -> list[dict]:
        return cls.list()

    @classmethod
    def list(cls, term: str | None = None) -> list[dict]:
        sql, params = cls._SELECT, ()
        if term and term.strip():
            sql += " WHERE c.category_name LIKE %s"
            params = (like(term),)
        return Database.fetch_all(sql + " GROUP BY c.category_id, c.category_name ORDER BY c.category_name", params)

    @classmethod
    def get_by_id(cls, category_id: int) -> dict | None:
        return Database.fetch_one(
            cls._SELECT + " WHERE c.category_id = %s GROUP BY c.category_id, c.category_name",
            (category_id,),
        )

    @staticmethod
    def add(name: str) -> int:
        clean = (name or "").strip()
        if not clean or len(clean) > 80:
            raise BusinessRuleError("Category name must be 1 to 80 characters.")
        return Database.execute("INSERT INTO categories (category_name) VALUES (%s)", (clean,))

    @staticmethod
    def rename(category_id: int, name: str) -> None:
        clean = (name or "").strip()
        if not clean or len(clean) > 80:
            raise BusinessRuleError("Category name must be 1 to 80 characters.")
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT category_id FROM categories WHERE category_id = %s FOR UPDATE", (category_id,))
            if not cur.fetchone():
                raise BusinessRuleError("This category no longer exists.")
            cur.execute("UPDATE categories SET category_name = %s WHERE category_id = %s", (clean, category_id))

    @staticmethod
    def update(category_id: int, name: str) -> None:
        CategoryRepo.rename(category_id, name)

    @staticmethod
    def delete(category_id: int) -> None:
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT category_id FROM categories WHERE category_id = %s FOR UPDATE", (category_id,))
            if not cur.fetchone():
                raise BusinessRuleError("This category no longer exists.")
            cur.execute("SELECT COUNT(*) AS n FROM books WHERE category_id = %s FOR UPDATE", (category_id,))
            row = cur.fetchone()
            if row["n"]:
                raise BusinessRuleError(f"This category is used by {row['n']} book title(s) and cannot be deleted.")
            cur.execute("DELETE FROM categories WHERE category_id = %s", (category_id,))


# ============================================================================
# Books
# ============================================================================
class BookRepo:
    _SELECT = (
        "SELECT b.book_id, b.isbn, b.title, b.author, b.publisher, b.category_id, c.category_name, "
        "b.publication_year, b.total_quantity, b.available_quantity "
        "FROM books b JOIN categories c ON c.category_id = b.category_id"
    )

    @classmethod
    def list(cls, term: str | None = None, category_id: int | None = None) -> list[dict]:
        sql, clauses, params = cls._SELECT, [], []
        if term and term.strip():
            text, isbn_part = like(term), like(re.sub(r"[\s-]", "", term))
            clauses.append("(b.title LIKE %s OR b.author LIKE %s OR b.isbn LIKE %s)")
            params.extend((text, text, isbn_part))
        if category_id is not None:
            clauses.append("b.category_id = %s")
            params.append(category_id)
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        return Database.fetch_all(sql + " ORDER BY b.title", tuple(params))

    @classmethod
    def get_by_id(cls, book_id: int) -> dict | None:
        return Database.fetch_one(cls._SELECT + " WHERE b.book_id = %s", (book_id,))

    @classmethod
    def get_by_isbn(cls, isbn: str) -> dict | None:
        clean_isbn = re.sub(r"[\s-]", "", (isbn or "").strip())
        return Database.fetch_one(cls._SELECT + " WHERE b.isbn = %s", (clean_isbn,))

    @staticmethod
    def add(data: dict) -> int:
        total = int(data["total_quantity"])
        if total < 0:
            raise BusinessRuleError("Total quantity cannot be negative.")
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT category_id FROM categories WHERE category_id = %s", (data["category_id"],))
            if not cur.fetchone():
                raise BusinessRuleError("The selected category no longer exists.")
            cur.execute(
                "INSERT INTO books (isbn, title, author, publisher, category_id, publication_year, "
                "total_quantity, available_quantity) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (data["isbn"], data["title"], data["author"], data["publisher"], data["category_id"],
                 data["publication_year"], total, total),
            )
            return cur.lastrowid

    @staticmethod
    def update(book_id: int, data: dict) -> None:
        total = int(data["total_quantity"])
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT total_quantity, available_quantity FROM books WHERE book_id = %s FOR UPDATE",
                        (book_id,))
            current = cur.fetchone()
            if not current:
                raise BusinessRuleError("This book no longer exists.")
            issued = current["total_quantity"] - current["available_quantity"]
            if total < issued:
                raise BusinessRuleError(
                    f"{issued} copies are currently issued, so total quantity cannot be below {issued}.")
            cur.execute("SELECT category_id FROM categories WHERE category_id = %s", (data["category_id"],))
            if not cur.fetchone():
                raise BusinessRuleError("The selected category no longer exists.")
            new_available = total - issued
            cur.execute(
                "UPDATE books SET isbn=%s, title=%s, author=%s, publisher=%s, category_id=%s, "
                "publication_year=%s, total_quantity=%s, available_quantity=%s WHERE book_id=%s",
                (data["isbn"], data["title"], data["author"], data["publisher"], data["category_id"],
                 data["publication_year"], total, new_available, book_id),
            )

    @staticmethod
    def delete(book_id: int) -> None:
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT book_id FROM books WHERE book_id = %s FOR UPDATE", (book_id,))
            if not cur.fetchone():
                raise BusinessRuleError("This book no longer exists.")
            cur.execute("SELECT COUNT(*) AS n FROM issue_records WHERE book_id = %s FOR UPDATE", (book_id,))
            row = cur.fetchone()
            if row["n"]:
                raise BusinessRuleError("This book has issue history and cannot be deleted.\n"
                                        "Set its total quantity to 0 instead if it is no longer available.")
            cur.execute("DELETE FROM books WHERE book_id = %s", (book_id,))


# ============================================================================
# Students
# ============================================================================
class StudentRepo:
    _SELECT = (
        "SELECT s.student_id, s.full_name, s.roll_number, s.department, s.course, s.semester, "
        "s.phone, s.email, s.registration_date, "
        "(SELECT COUNT(*) FROM issue_records i WHERE i.student_id = s.student_id "
        " AND i.status = 'Issued') AS borrowed FROM students s"
    )

    @classmethod
    def list(cls, term: str | None = None) -> list[dict]:
        sql, params = cls._SELECT, ()
        if term and term.strip():
            p = like(term)
            sql += (" WHERE s.full_name LIKE %s OR s.roll_number LIKE %s OR s.department LIKE %s "
                    "OR s.course LIKE %s OR s.phone LIKE %s OR s.email LIKE %s")
            params = (p,) * 6
        return Database.fetch_all(sql + " ORDER BY s.full_name", params)

    @classmethod
    def get_by_id(cls, student_id: int) -> dict | None:
        return Database.fetch_one(cls._SELECT + " WHERE s.student_id = %s", (student_id,))

    @classmethod
    def get_by_roll(cls, roll_number: str) -> dict | None:
        return Database.fetch_one(cls._SELECT + " WHERE s.roll_number = %s", ((roll_number or "").strip(),))

    @staticmethod
    def add(data: dict) -> int:
        semester = int(data["semester"])
        if not 1 <= semester <= 12:
            raise BusinessRuleError("Semester must be between 1 and 12.")
        return Database.execute(
            "INSERT INTO students (full_name, roll_number, department, course, semester, phone, email, "
            "registration_date) VALUES (%s, %s, %s, %s, %s, %s, %s, CURDATE())",
            (data["full_name"], data["roll_number"], data["department"], data["course"],
             semester, data["phone"], data["email"]),
        )

    @staticmethod
    def update(student_id: int, data: dict) -> None:
        semester = int(data["semester"])
        if not 1 <= semester <= 12:
            raise BusinessRuleError("Semester must be between 1 and 12.")
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT student_id FROM students WHERE student_id = %s FOR UPDATE", (student_id,))
            if not cur.fetchone():
                raise BusinessRuleError("This student no longer exists.")
            cur.execute(
                "UPDATE students SET full_name=%s, roll_number=%s, department=%s, course=%s, semester=%s, "
                "phone=%s, email=%s WHERE student_id=%s",
                (data["full_name"], data["roll_number"], data["department"], data["course"],
                 semester, data["phone"], data["email"], student_id),
            )

    @staticmethod
    def delete(student_id: int) -> None:
        with Database.cursor(write=True) as cur:
            cur.execute("SELECT student_id FROM students WHERE student_id = %s FOR UPDATE", (student_id,))
            if not cur.fetchone():
                raise BusinessRuleError("This student no longer exists.")
            cur.execute("SELECT COUNT(*) AS n FROM issue_records WHERE student_id = %s FOR UPDATE", (student_id,))
            issues_n = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM fines WHERE student_id = %s FOR UPDATE", (student_id,))
            fines_n = cur.fetchone()["n"]
            if issues_n or fines_n:
                raise BusinessRuleError("This student has borrowing records and cannot be deleted.")
            cur.execute("DELETE FROM students WHERE student_id = %s", (student_id,))

    @staticmethod
    def history(student_id: int) -> list[dict]:
        return Database.fetch_all(
            "SELECT ir.issue_id, b.title, b.isbn, ir.issue_date, ir.due_date, r.return_date, ir.status, "
            "COALESCE(r.days_overdue, GREATEST(DATEDIFF(CURDATE(), ir.due_date), 0)) AS days_overdue, "
            "f.amount AS fine_amount, f.status AS fine_status "
            "FROM issue_records ir JOIN books b ON b.book_id = ir.book_id "
            "LEFT JOIN `returns` r ON r.issue_id = ir.issue_id "
            "LEFT JOIN fines f ON f.return_id = r.return_id "
            "WHERE ir.student_id = %s ORDER BY ir.issue_date DESC, ir.issue_id DESC",
            (student_id,),
        )


# ============================================================================
# Issue / return
# ============================================================================
class IssueRepo:
    _RETURN_SELECT = (
        "SELECT r.return_id, r.issue_id, s.student_id, s.roll_number, s.full_name, b.book_id, b.title, b.isbn, "
        "ir.issue_date, ir.due_date, r.return_date, r.days_overdue, r.fine_amount, "
        "COALESCE(u.full_name, 'System') AS processed_by_name, r.created_at, "
        "COALESCE(f.status, 'No Fine') AS fine_status "
        "FROM `returns` r JOIN issue_records ir ON ir.issue_id = r.issue_id "
        "JOIN students s ON s.student_id = ir.student_id "
        "JOIN books b ON b.book_id = ir.book_id "
        "LEFT JOIN users u ON u.user_id = r.processed_by "
        "LEFT JOIN fines f ON f.return_id = r.return_id"
    )
    _HISTORY_SELECT = (
        "SELECT ir.issue_id, r.return_id, s.student_id, s.roll_number, s.full_name, b.book_id, b.title, b.isbn, "
        "ir.issue_date, ir.due_date, r.return_date, ir.status, "
        "COALESCE(u_iss.full_name, 'System') AS issued_by_name, "
        "COALESCE(u_ret.full_name, '') AS processed_by_name, "
        "COALESCE(r.days_overdue, GREATEST(DATEDIFF(CURDATE(), ir.due_date), 0)) AS days_overdue, "
        "COALESCE(r.fine_amount, GREATEST(DATEDIFF(CURDATE(), ir.due_date), 0) * %s) AS fine_amount "
        "FROM issue_records ir JOIN students s ON s.student_id = ir.student_id "
        "JOIN books b ON b.book_id = ir.book_id "
        "LEFT JOIN users u_iss ON u_iss.user_id = ir.issued_by "
        "LEFT JOIN `returns` r ON r.issue_id = ir.issue_id "
        "LEFT JOIN users u_ret ON u_ret.user_id = r.processed_by"
    )

    @staticmethod
    def issue_book(student_id: int, book_id: int, user_id: int) -> dict:
        """Issue one copy inside a single transaction (locks student + book rows)."""
        settings = SettingsRepo.get_all()
        loan_days = int(settings["loan_period_days"])
        max_books = int(settings["max_books_per_student"])
        if loan_days < 0:
            raise BusinessRuleError("Loan period days cannot be negative.")
        if max_books < 1:
            raise BusinessRuleError("Maximum books per student must be at least 1.")
        with Database.cursor(write=True) as cur:
            if user_id is not None:
                cur.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    raise BusinessRuleError("The issuing staff account no longer exists.")
            cur.execute("SELECT student_id, full_name FROM students WHERE student_id = %s FOR UPDATE",
                        (student_id,))
            student = cur.fetchone()
            if not student:
                raise BusinessRuleError("The selected student no longer exists.")
            cur.execute("SELECT book_id, title, available_quantity FROM books WHERE book_id = %s FOR UPDATE",
                        (book_id,))
            book = cur.fetchone()
            if not book:
                raise BusinessRuleError("The selected book no longer exists.")
            if book["available_quantity"] <= 0:
                raise BusinessRuleError(f"'{book['title']}' has no copies available right now.")
            cur.execute("SELECT COUNT(*) AS n FROM issue_records WHERE student_id = %s AND status = 'Issued' FOR UPDATE",
                        (student_id,))
            if cur.fetchone()["n"] >= max_books:
                raise BusinessRuleError(
                    f"{student['full_name']} already has the maximum of {max_books} books issued.")
            cur.execute("SELECT 1 AS x FROM issue_records WHERE student_id = %s AND book_id = %s "
                        "AND status = 'Issued' LIMIT 1 FOR UPDATE", (student_id, book_id))
            if cur.fetchone():
                raise BusinessRuleError("This student already has a copy of this book.")
            cur.execute(
                "INSERT INTO issue_records (student_id, book_id, issue_date, due_date, status, issued_by) "
                "VALUES (%s, %s, CURDATE(), DATE_ADD(CURDATE(), INTERVAL %s DAY), 'Issued', %s)",
                (student_id, book_id, loan_days, user_id),
            )
            issue_id = cur.lastrowid
            cur.execute("UPDATE books SET available_quantity = available_quantity - 1 "
                        "WHERE book_id = %s AND available_quantity > 0", (book_id,))
            if cur.rowcount != 1:
                raise BusinessRuleError("Could not reserve a copy. Please try again.")
            cur.execute("SELECT issue_date, due_date FROM issue_records WHERE issue_id = %s", (issue_id,))
            dates = cur.fetchone()
            return {"issue_id": issue_id, "student": student["full_name"], "title": book["title"],
                    "issue_date": dates["issue_date"], "due_date": dates["due_date"]}

    @staticmethod
    def return_book(issue_id: int, user_id: int) -> dict:
        """Return one copy inside a single transaction; creates a fine if overdue."""
        rate = SettingsRepo.fine_per_day()
        if rate < 0:
            raise BusinessRuleError("Fine per day cannot be negative.")
        with Database.cursor(write=True) as cur:
            if user_id is not None:
                cur.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    raise BusinessRuleError("The processing staff account no longer exists.")
            cur.execute("SELECT issue_id, student_id, book_id, due_date, status FROM issue_records "
                        "WHERE issue_id = %s FOR UPDATE", (issue_id,))
            record = cur.fetchone()
            if not record:
                raise BusinessRuleError("This issue record does not exist.")
            if record["status"] == "Returned":
                raise BusinessRuleError("This book has already been returned.")
            cur.execute("SELECT book_id, total_quantity, available_quantity FROM books WHERE book_id = %s FOR UPDATE",
                        (record["book_id"],))
            if not cur.fetchone():
                raise BusinessRuleError("The associated book record no longer exists.")
            cur.execute("SELECT CURDATE() AS today")
            today = cur.fetchone()["today"]
            days_overdue = max(0, (today - record["due_date"]).days)
            fine = (rate * days_overdue).quantize(Decimal("0.01"))
            cur.execute(
                "INSERT INTO `returns` (issue_id, return_date, days_overdue, fine_amount, processed_by) "
                "VALUES (%s, %s, %s, %s, %s)", (issue_id, today, days_overdue, fine, user_id))
            return_id = cur.lastrowid
            cur.execute("UPDATE issue_records SET status = 'Returned' WHERE issue_id = %s", (issue_id,))
            cur.execute("UPDATE books SET available_quantity = LEAST(available_quantity + 1, total_quantity) "
                        "WHERE book_id = %s", (record["book_id"],))
            if fine > 0:
                cur.execute("INSERT INTO fines (return_id, student_id, amount, status) "
                            "VALUES (%s, %s, %s, 'Pending')", (return_id, record["student_id"], fine))
            return {"return_id": return_id, "days_overdue": days_overdue, "fine": fine, "return_date": today}

    @classmethod
    def get_by_id(cls, issue_id: int) -> dict | None:
        rate = SettingsRepo.fine_per_day()
        return Database.fetch_one(cls._HISTORY_SELECT + " WHERE ir.issue_id = %s", (rate, issue_id))

    @classmethod
    def get_return_by_id(cls, return_id: int) -> dict | None:
        return Database.fetch_one(cls._RETURN_SELECT + " WHERE r.return_id = %s", (return_id,))

    @staticmethod
    def list_issued(term: str | None = None, overdue_only: bool = False) -> list[dict]:
        """Currently issued books with live overdue days, estimated fine and issuer."""
        rate = SettingsRepo.fine_per_day()
        sql = ("SELECT ir.issue_id, s.student_id, s.roll_number, s.full_name, b.book_id, b.title, b.isbn, "
               "ir.issue_date, ir.due_date, ir.status, ir.created_at, "
               "COALESCE(u.full_name, 'System') AS issued_by_name, "
               "GREATEST(DATEDIFF(CURDATE(), ir.due_date), 0) AS days_overdue "
               "FROM issue_records ir JOIN students s ON s.student_id = ir.student_id "
               "JOIN books b ON b.book_id = ir.book_id "
               "LEFT JOIN users u ON u.user_id = ir.issued_by "
               "WHERE ir.status = 'Issued'")
        params: tuple = ()
        if overdue_only:
            sql += " AND ir.due_date < CURDATE()"
        if term and term.strip():
            p = like(term)
            sql += " AND (s.full_name LIKE %s OR s.roll_number LIKE %s OR b.title LIKE %s OR b.isbn LIKE %s)"
            params = (p, p, p, like(re.sub(r"[\s-]", "", term)))
        rows = Database.fetch_all(sql + " ORDER BY ir.due_date ASC, ir.issue_id", params)
        for row in rows:
            row["fine_due"] = rate * row["days_overdue"]
        return rows

    @classmethod
    def list_returns(cls, term: str | None = None, limit: int = 500) -> list[dict]:
        """Rows from the `returns` entity joined with issue, student, book, staff and fine status."""
        sql, params = cls._RETURN_SELECT, ()
        if term and term.strip():
            p = like(term)
            sql += " WHERE (s.full_name LIKE %s OR s.roll_number LIKE %s OR b.title LIKE %s OR b.isbn LIKE %s)"
            params = (p, p, p, like(re.sub(r"[\s-]", "", term)))
        sql += " ORDER BY r.return_date DESC, r.return_id DESC LIMIT %s"
        return Database.fetch_all(sql, params + (max(1, int(limit)),))

    @classmethod
    def list_history(cls, term: str | None = None, limit: int = 1000) -> list[dict]:
        """Every issue record (issued + returned), newest first."""
        rate = SettingsRepo.fine_per_day()
        sql, params = cls._HISTORY_SELECT, (rate,)
        if term and term.strip():
            p = like(term)
            sql += " WHERE (s.full_name LIKE %s OR s.roll_number LIKE %s OR b.title LIKE %s OR b.isbn LIKE %s)"
            params += (p, p, p, like(re.sub(r"[\s-]", "", term)))
        sql += " ORDER BY ir.issue_date DESC, ir.issue_id DESC LIMIT %s"
        return Database.fetch_all(sql, params + (max(1, int(limit)),))


# ============================================================================
# Fines
# ============================================================================
class FineRepo:
    _VALID_STATUSES = ("Pending", "Paid")
    _BASE = (
        "SELECT f.fine_id, f.return_id, f.student_id, s.roll_number, s.full_name, b.title, "
        "ir.due_date, r.return_date, r.days_overdue, f.amount, f.status, f.payment_date, "
        "f.payment_method, COALESCE(u.full_name, '') AS collected_by_name "
        "FROM fines f JOIN students s ON s.student_id = f.student_id "
        "JOIN `returns` r ON r.return_id = f.return_id "
        "JOIN issue_records ir ON ir.issue_id = r.issue_id "
        "JOIN books b ON b.book_id = ir.book_id "
        "LEFT JOIN users u ON u.user_id = f.collected_by"
    )

    @classmethod
    def list(cls, status: str | None = None, term: str | None = None) -> list[dict]:
        sql, clauses, params = cls._BASE, [], []
        if status is not None:
            if status not in cls._VALID_STATUSES:
                raise BusinessRuleError("Fine status must be Pending or Paid.")
            clauses.append("f.status = %s")
            params.append(status)
        if term and term.strip():
            p = like(term)
            clauses.append("(s.full_name LIKE %s OR s.roll_number LIKE %s OR b.title LIKE %s)")
            params.extend((p, p, p))
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        if status == "Paid":
            order = " ORDER BY f.payment_date DESC, f.fine_id DESC"
        elif status == "Pending":
            order = " ORDER BY r.return_date, f.fine_id"
        else:
            order = " ORDER BY f.status DESC, f.payment_date DESC, f.fine_id DESC"
        return Database.fetch_all(sql + order, tuple(params))

    @classmethod
    def by_status(cls, status: str, term: str | None = None) -> list[dict]:
        return cls.list(status=status, term=term)

    @classmethod
    def get_by_id(cls, fine_id: int) -> dict | None:
        return Database.fetch_one(cls._BASE + " WHERE f.fine_id = %s", (fine_id,))

    @staticmethod
    def summary() -> dict:
        row = Database.fetch_one(
            "SELECT COALESCE(SUM(CASE WHEN status = 'Pending' THEN amount END), 0) AS pending, "
            "COALESCE(SUM(CASE WHEN status = 'Paid' THEN amount END), 0) AS collected FROM fines")
        days = Database.fetch_one(
            "SELECT COALESCE(SUM(GREATEST(DATEDIFF(CURDATE(), due_date), 0)), 0) AS d "
            "FROM issue_records WHERE status = 'Issued'")
        accruing = SettingsRepo.fine_per_day() * int(days["d"])
        return {"pending": row["pending"], "collected": row["collected"], "accruing": accruing}

    @staticmethod
    def record_payment(fine_id: int, method: str, user_id: int) -> None:
        clean_method = (method or "").strip()
        if not clean_method:
            raise BusinessRuleError("Please select a payment method.")
        if len(clean_method) > 20:
            raise BusinessRuleError("Payment method must be at most 20 characters.")
        with Database.cursor(write=True) as cur:
            if user_id is not None:
                cur.execute("SELECT user_id FROM users WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    raise BusinessRuleError("The collecting staff account no longer exists.")
            cur.execute("SELECT status FROM fines WHERE fine_id = %s FOR UPDATE", (fine_id,))
            fine = cur.fetchone()
            if not fine:
                raise BusinessRuleError("This fine record does not exist.")
            if fine["status"] == "Paid":
                raise BusinessRuleError("This fine has already been paid.")
            cur.execute("UPDATE fines SET status = 'Paid', payment_date = NOW(), payment_method = %s, "
                        "collected_by = %s WHERE fine_id = %s", (clean_method, user_id, fine_id))


# ============================================================================
# Dashboard
# ============================================================================
class DashboardRepo:
    @staticmethod
    def stats() -> dict:
        row = Database.fetch_one(
            "SELECT "
            "(SELECT COALESCE(SUM(total_quantity), 0) FROM books) AS total_books, "
            "(SELECT COUNT(*) FROM books) AS total_titles, "
            "(SELECT COUNT(*) FROM students) AS total_students, "
            "(SELECT COALESCE(SUM(available_quantity), 0) FROM books) AS available_books, "
            "(SELECT COUNT(*) FROM issue_records WHERE status = 'Issued') AS issued_books, "
            "(SELECT COUNT(*) FROM issue_records WHERE status = 'Issued' AND due_date < CURDATE()) AS overdue_books, "
            "(SELECT COALESCE(SUM(amount), 0) FROM fines WHERE status = 'Paid') AS fines_collected, "
            "(SELECT COALESCE(SUM(amount), 0) FROM fines WHERE status = 'Pending') AS fines_pending")
        return {k: (int(v) if k not in ("fines_collected", "fines_pending") else v) for k, v in row.items()}

    @staticmethod
    def category_distribution() -> list[dict]:
        return Database.fetch_all(
            "SELECT c.category_name, COALESCE(SUM(b.total_quantity), 0) AS copies "
            "FROM categories c LEFT JOIN books b ON b.category_id = c.category_id "
            "GROUP BY c.category_id, c.category_name HAVING copies > 0 ORDER BY copies DESC")

    @staticmethod
    def monthly_activity(months: int = 6) -> dict:
        months = max(1, int(months))
        today = date.today()
        slots = []
        year, month = today.year, today.month
        for _ in range(months):
            slots.append((year, month))
            month -= 1
            if month == 0:
                year, month = year - 1, 12
        slots.reverse()
        start = date(slots[0][0], slots[0][1], 1)
        issues = Database.fetch_all(
            "SELECT YEAR(issue_date) AS y, MONTH(issue_date) AS m, COUNT(*) AS c FROM issue_records "
            "WHERE issue_date >= %s GROUP BY YEAR(issue_date), MONTH(issue_date)", (start,))
        returns = Database.fetch_all(
            "SELECT YEAR(return_date) AS y, MONTH(return_date) AS m, COUNT(*) AS c FROM `returns` "
            "WHERE return_date >= %s GROUP BY YEAR(return_date), MONTH(return_date)", (start,))
        issue_map = {(r["y"], r["m"]): r["c"] for r in issues}
        return_map = {(r["y"], r["m"]): r["c"] for r in returns}
        return {
            "labels": [f"{calendar.month_abbr[m]} {str(y)[2:]}" for y, m in slots],
            "issued": [issue_map.get(s, 0) for s in slots],
            "returned": [return_map.get(s, 0) for s in slots],
        }

    @staticmethod
    def recent_activity(limit: int = 10) -> list[dict]:
        return Database.fetch_all(
            "(SELECT ir.issue_date AS activity_date, 'Issued' AS activity, s.full_name, s.roll_number, "
            "b.title, COALESCE(u.full_name, 'System') AS staff_name, ir.issue_id AS ref "
            "FROM issue_records ir JOIN students s ON s.student_id = ir.student_id "
            "JOIN books b ON b.book_id = ir.book_id LEFT JOIN users u ON u.user_id = ir.issued_by) "
            "UNION ALL "
            "(SELECT r.return_date, 'Returned', s.full_name, s.roll_number, b.title, "
            "COALESCE(u.full_name, 'System') AS staff_name, r.issue_id "
            "FROM `returns` r JOIN issue_records ir ON ir.issue_id = r.issue_id "
            "JOIN students s ON s.student_id = ir.student_id JOIN books b ON b.book_id = ir.book_id "
            "LEFT JOIN users u ON u.user_id = r.processed_by) "
            "ORDER BY activity_date DESC, ref DESC LIMIT %s", (max(1, int(limit)),))


# ============================================================================
# Reports
# ============================================================================
class ReportRepo:
    REPORTS = {
        "all_books": "All Books Report",
        "available_books": "Available Books Report",
        "issued_books": "Issued Books Report",
        "returned_books": "Returned Books Report",
        "overdue_books": "Overdue Books Report",
        "student_history": "Student Borrowing History",
        "fine_collection": "Fine Collection Report",
    }

    _BOOK_COLUMNS = (
        "SELECT b.book_id AS `Book ID`, b.isbn AS `ISBN`, b.title AS `Title`, b.author AS `Author`, "
        "b.publisher AS `Publisher`, c.category_name AS `Category`, b.publication_year AS `Year`, "
        "b.total_quantity AS `Total`, b.available_quantity AS `Available` "
        "FROM books b JOIN categories c ON c.category_id = b.category_id"
    )
    _ISSUE_COLUMNS = (
        "SELECT ir.issue_id AS `Issue ID`, s.roll_number AS `Roll No`, s.full_name AS `Student`, "
        "b.isbn AS `ISBN`, b.title AS `Book`, ir.issue_date AS `Issue Date`, ir.due_date AS `Due Date`"
    )
    _ISSUE_JOINS = (" FROM issue_records ir JOIN students s ON s.student_id = ir.student_id "
                    "JOIN books b ON b.book_id = ir.book_id")

    @classmethod
    def run(cls, key: str, student_id: int | None = None):
        """Return (columns, rows) for the requested report."""
        if key == "all_books":
            return Database.fetch_table(cls._BOOK_COLUMNS + " ORDER BY b.title")
        if key == "available_books":
            return Database.fetch_table(cls._BOOK_COLUMNS + " WHERE b.available_quantity > 0 ORDER BY b.title")
        if key == "issued_books":
            return Database.fetch_table(
                cls._ISSUE_COLUMNS + ", GREATEST(DATEDIFF(CURDATE(), ir.due_date), 0) AS `Days Overdue`"
                + cls._ISSUE_JOINS + " WHERE ir.status = 'Issued' ORDER BY ir.due_date")
        if key == "returned_books":
            return Database.fetch_table(
                cls._ISSUE_COLUMNS + ", r.return_date AS `Return Date`, r.days_overdue AS `Days Overdue`, "
                "r.fine_amount AS `Fine Amount`" + cls._ISSUE_JOINS +
                " JOIN `returns` r ON r.issue_id = ir.issue_id ORDER BY r.return_date DESC")
        if key == "overdue_books":
            rate = SettingsRepo.fine_per_day()
            return Database.fetch_table(
                cls._ISSUE_COLUMNS + ", DATEDIFF(CURDATE(), ir.due_date) AS `Days Overdue`, "
                "DATEDIFF(CURDATE(), ir.due_date) * %s AS `Estimated Fine`" + cls._ISSUE_JOINS +
                " WHERE ir.status = 'Issued' AND ir.due_date < CURDATE() ORDER BY `Days Overdue` DESC", (rate,))
        if key == "student_history":
            if not student_id:
                raise BusinessRuleError("Please select a student for this report.")
            return Database.fetch_table(
                cls._ISSUE_COLUMNS + ", r.return_date AS `Return Date`, ir.status AS `Status`, "
                "COALESCE(r.days_overdue, GREATEST(DATEDIFF(CURDATE(), ir.due_date), 0)) AS `Days Overdue`, "
                "f.amount AS `Fine Amount`, f.status AS `Fine Status`" + cls._ISSUE_JOINS +
                " LEFT JOIN `returns` r ON r.issue_id = ir.issue_id LEFT JOIN fines f ON f.return_id = r.return_id "
                "WHERE ir.student_id = %s ORDER BY ir.issue_date DESC", (student_id,))
        if key == "fine_collection":
            return Database.fetch_table(
                "SELECT f.fine_id AS `Fine ID`, s.roll_number AS `Roll No`, s.full_name AS `Student`, "
                "b.title AS `Book`, r.days_overdue AS `Days Overdue`, f.amount AS `Amount`, "
                "f.status AS `Status`, f.payment_date AS `Payment Date`, f.payment_method AS `Method` "
                "FROM fines f JOIN students s ON s.student_id = f.student_id "
                "JOIN `returns` r ON r.return_id = f.return_id "
                "JOIN issue_records ir ON ir.issue_id = r.issue_id JOIN books b ON b.book_id = ir.book_id "
                "ORDER BY f.status DESC, f.payment_date DESC, f.fine_id DESC")
        raise BusinessRuleError("Unknown report type.")
