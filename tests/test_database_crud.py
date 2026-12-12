"""Unit tests for SQL schema alignment and database repository CRUD/transaction logic."""
import re
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from mysql.connector import IntegrityError, errorcode

import database
from config.settings import SQL_SCRIPT
from exceptions import BusinessRuleError


class FakeCursor:
    """In-memory mock cursor yielding scripted fetchone/fetchall results and recording SQL."""

    def __init__(self, fetchone_results=None, fetchall_results=None, lastrowid=101, rowcount=1):
        self._fetchone_results = list(fetchone_results or [])
        self._fetchall_results = list(fetchall_results or [])
        self.executed = []
        self.lastrowid = lastrowid
        self.rowcount = rowcount
        self.closed = False

    def execute(self, sql, params=()):
        self.executed.append((sql, params))

    def fetchone(self):
        return self._fetchone_results.pop(0) if self._fetchone_results else None

    def fetchall(self):
        return self._fetchall_results.pop(0) if self._fetchall_results else []

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cur: FakeCursor):
        self._cur = cur
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self, dictionary=True, buffered=True):
        return self._cur

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class TestSchemaAlignment(unittest.TestCase):
    def test_er_entities_present_in_library_sql(self):
        sql = Path(SQL_SCRIPT).read_text(encoding="utf-8")
        expected_tables = [
            "users", "students", "categories", "books",
            "issue_records", "returns", "fines", "settings",
        ]
        for table in expected_tables:
            pattern = rf"CREATE TABLE\s+`?{table}`?\s*\("
            self.assertRegex(sql, pattern, f"Missing CREATE TABLE for ER entity '{table}'")

        # Verify key ER relationship columns
        for col in ("issued_by", "processed_by", "collected_by", "return_id", "issue_id", "category_id"):
            self.assertIn(col, sql)


class TestDatabaseTransactionsAndCRUD(unittest.TestCase):
    def test_cursor_commits_and_rolls_back_on_error(self):
        cur = FakeCursor()
        conn = FakeConnection(cur)
        with patch.object(database.Database, "connect", return_value=conn):
            with database.Database.cursor(write=True) as c:
                c.execute("SELECT 1")
        self.assertTrue(conn.committed)
        self.assertFalse(conn.rolled_back)
        self.assertTrue(conn.closed and cur.closed)

        cur_err = FakeCursor()
        conn_err = FakeConnection(cur_err)

        def fail_execute(_sql, _params=()):
            raise IntegrityError(msg="Duplicate entry '978' for key 'uq_books_isbn'",
                                 errno=errorcode.ER_DUP_ENTRY)

        cur_err.execute = fail_execute
        with patch.object(database.Database, "connect", return_value=conn_err):
            with self.assertRaises(BusinessRuleError) as ctx:
                with database.Database.cursor(write=True) as c:
                    c.execute("INSERT INTO books ...", ())
        self.assertIn("ISBN", str(ctx.exception))
        self.assertTrue(conn_err.rolled_back)
        self.assertFalse(conn_err.committed)

    def test_user_repo_guards_last_admin_and_audit_history(self):
        # Cannot demote last Admin
        cur = FakeCursor(fetchone_results=[{"role": "Admin"}, {"n": 1}])
        conn = FakeConnection(cur)
        with patch.object(database.Database, "connect", return_value=conn):
            with self.assertRaises(BusinessRuleError):
                database.UserRepo.update(1, {"username": "admin", "full_name": "Admin", "role": "Librarian"})
        self.assertTrue(conn.rolled_back)

        # Cannot delete self
        with self.assertRaises(BusinessRuleError):
            database.UserRepo.delete(1, 1)

        # Cannot delete staff with audit records
        cur_del = FakeCursor(fetchone_results=[
            {"role": "Librarian"},
            {"n": 2},
            {"n": 0},
            {"n": 1},
        ])
        conn_del = FakeConnection(cur_del)
        with patch.object(database.Database, "connect", return_value=conn_del):
            with self.assertRaises(BusinessRuleError) as ctx:
                database.UserRepo.delete(2, 1)
        self.assertIn("2 book issue(s)", str(ctx.exception))
        self.assertIn("1 fine collection(s)", str(ctx.exception))

    def test_category_book_student_delete_guards(self):
        # Category delete blocked when books exist
        cur_cat = FakeCursor(fetchone_results=[{"category_id": 1}, {"n": 3}])
        with patch.object(database.Database, "connect", return_value=FakeConnection(cur_cat)):
            with self.assertRaises(BusinessRuleError):
                database.CategoryRepo.delete(1)

        # Book update blocked when total < issued
        cur_book = FakeCursor(fetchone_results=[{"total_quantity": 5, "available_quantity": 2}])
        with patch.object(database.Database, "connect", return_value=FakeConnection(cur_book)):
            with self.assertRaises(BusinessRuleError):
                database.BookRepo.update(1, {
                    "isbn": "9780132350884", "title": "Clean Code", "author": "Martin",
                    "publisher": None, "category_id": 1, "publication_year": 2008, "total_quantity": 2,
                })

        # Student delete blocked when borrowing/fine records exist
        cur_stu = FakeCursor(fetchone_results=[{"student_id": 1}, {"n": 1}, {"n": 0}])
        with patch.object(database.Database, "connect", return_value=FakeConnection(cur_stu)):
            with self.assertRaises(BusinessRuleError):
                database.StudentRepo.delete(1)

    def test_issue_book_transaction_success_and_limits(self):
        settings = {"loan_period_days": "14", "max_books_per_student": "3", "fine_per_day": "2.00"}
        today = date(2026, 12, 12)
        due = today + timedelta(days=14)

        cur = FakeCursor(
            fetchone_results=[
                {"user_id": 1},
                {"student_id": 1, "full_name": "Aarav Sharma"},
                {"book_id": 2, "title": "Clean Code", "available_quantity": 3},
                {"n": 1},
                None,
                {"issue_date": today, "due_date": due},
            ],
            lastrowid=19,
            rowcount=1,
        )
        conn = FakeConnection(cur)
        with patch.object(database.SettingsRepo, "get_all", return_value=settings), \
             patch.object(database.Database, "connect", return_value=conn):
            res = database.IssueRepo.issue_book(1, 2, 1)
        self.assertEqual(res["issue_id"], 19)
        self.assertEqual(res["due_date"], due)
        self.assertTrue(conn.committed)

        # Borrow limit reached
        cur_lim = FakeCursor(fetchone_results=[
            {"user_id": 1},
            {"student_id": 1, "full_name": "Aarav Sharma"},
            {"book_id": 2, "title": "Clean Code", "available_quantity": 3},
            {"n": 3},
        ])
        with patch.object(database.SettingsRepo, "get_all", return_value=settings), \
             patch.object(database.Database, "connect", return_value=FakeConnection(cur_lim)):
            with self.assertRaises(BusinessRuleError):
                database.IssueRepo.issue_book(1, 2, 1)

    def test_return_book_and_fine_payment_transactions(self):
        today = date(2026, 12, 12)
        due = today - timedelta(days=5)
        cur_ret = FakeCursor(
            fetchone_results=[
                {"user_id": 1},
                {"issue_id": 10, "student_id": 1, "book_id": 2, "due_date": due, "status": "Issued"},
                {"book_id": 2},
                {"today": today},
            ],
            lastrowid=9,
        )
        conn_ret = FakeConnection(cur_ret)
        with patch.object(database.SettingsRepo, "fine_per_day", return_value=Decimal("2.00")), \
             patch.object(database.Database, "connect", return_value=conn_ret):
            res = database.IssueRepo.return_book(10, 1)
        self.assertEqual(res["return_id"], 9)
        self.assertEqual(res["days_overdue"], 5)
        self.assertEqual(res["fine"], Decimal("10.00"))
        self.assertTrue(any("INSERT INTO fines" in sql for sql, _ in cur_ret.executed))
        self.assertTrue(conn_ret.committed)

        # Double payment blocked
        cur_pay = FakeCursor(fetchone_results=[{"user_id": 1}, {"status": "Paid"}])
        with patch.object(database.Database, "connect", return_value=FakeConnection(cur_pay)):
            with self.assertRaises(BusinessRuleError):
                database.FineRepo.record_payment(1, "UPI", 1)


if __name__ == "__main__":
    unittest.main()
