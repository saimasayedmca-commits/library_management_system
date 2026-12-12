"""Unit tests for backend modules: validators, security, utils, exporters, exceptions."""
import csv
import tempfile
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import exporters
import security
import utils
import validators
from exceptions import AuthorizationError, ValidationError


class TestValidators(unittest.TestCase):
    def test_required_and_optional(self):
        self.assertEqual(validators.required("  Clean Code  ", "Title"), "Clean Code")
        with self.assertRaises(ValidationError):
            validators.required("   ", "Title")
        with self.assertRaises(ValidationError):
            validators.required("a" * 10, "Title", max_len=5)
        self.assertEqual(validators.optional(None, "Publisher"), "")
        with self.assertRaises(ValidationError):
            validators.optional("x" * 6, "Publisher", max_len=5)

    def test_isbn_validation(self):
        self.assertEqual(validators.isbn("978-0-13-235088-4"), "9780132350884")
        self.assertEqual(validators.isbn("013235088x"), "013235088X")
        for bad in ("", "12345", "978013235088A"):
            with self.assertRaises(ValidationError):
                validators.isbn(bad)

    def test_numeric_and_year_validation(self):
        self.assertEqual(validators.integer(" 42 ", "Qty", 0, 100), 42)
        for bad in (True, "3.14", "1_0", "101", "-1"):
            with self.assertRaises(ValidationError):
                validators.integer(bad, "Qty", 0, 100)

        self.assertEqual(validators.decimal_number("2.556", "Fine", 0, 100), 2.56)
        for bad in (False, "nan", "inf", "1_0.5", "-0.1", "abc"):
            with self.assertRaises(ValidationError):
                validators.decimal_number(bad, "Fine", 0, 100)

        self.assertEqual(validators.publication_year("2020"), 2020)
        with self.assertRaises(ValidationError):
            validators.publication_year("999")

    def test_contact_and_identity_validators(self):
        self.assertEqual(validators.phone("+91 98765-43210"), "9876543210")
        for bad in ("1234567890", "987654321", "98765abcde"):
            with self.assertRaises(ValidationError):
                validators.phone(bad)

        self.assertEqual(validators.email("aarav.sharma@example.com"), "aarav.sharma@example.com")
        for bad in ("", "bad..email@example.com", ".user@example.com", "user@-bad.com"):
            with self.assertRaises(ValidationError):
                validators.email(bad)

        self.assertEqual(validators.roll_number("mca-2401"), "MCA-2401")
        with self.assertRaises(ValidationError):
            validators.roll_number("ab")

        self.assertEqual(validators.username("meera.lib"), "meera.lib")
        with self.assertRaises(ValidationError):
            validators.username("ab")

        self.assertEqual(validators.password_strength("Admin@123"), "Admin@123")
        for bad in (None, "short1", "OnlyLetters", "12345678"):
            with self.assertRaises(ValidationError):
                validators.password_strength(bad)


class TestSecurity(unittest.TestCase):
    def tearDown(self):
        security.Session.logout()

    def test_password_hashing_and_verification(self):
        hashed = security.hash_password("Admin@123")
        self.assertTrue(hashed.startswith("pbkdf2_sha256$200000$"))
        self.assertTrue(security.verify_password("Admin@123", hashed))
        self.assertFalse(security.verify_password("Wrong@123", hashed))
        self.assertFalse(security.verify_password("Admin@123", "malformed$hash"))
        self.assertFalse(security.verify_password("Admin@123", "pbkdf2_sha256$0$aa$bb"))
        self.assertFalse(security.verify_password(None, hashed))

    def test_session_and_role_guards(self):
        security.Session.logout()
        self.assertFalse(security.Session.is_authenticated())
        self.assertFalse(security.Session.is_admin())
        with self.assertRaises(AuthorizationError):
            security.Session.user()
        with self.assertRaises(AuthorizationError):
            security.Session.require_admin()

        security.Session.login({"user_id": 2, "username": "lib1", "full_name": "Lib User", "role": "Librarian"})
        self.assertTrue(security.Session.is_authenticated())
        self.assertEqual(security.Session.user_id(), 2)
        self.assertEqual(security.Session.role(), "Librarian")
        self.assertTrue(security.Session.has_role("Admin", "Librarian"))
        self.assertFalse(security.Session.is_admin())
        with self.assertRaises(AuthorizationError):
            security.Session.require_admin()

        security.Session.login({"user_id": 1, "username": "admin", "full_name": "Admin User", "role": "Admin"})
        self.assertTrue(security.Session.is_admin())
        security.Session.require_admin()


class TestUtilsAndExporters(unittest.TestCase):
    def test_format_cell_and_money(self):
        self.assertEqual(utils.format_cell(None), "")
        self.assertEqual(utils.format_cell(date(2026, 12, 12)), "2026-12-12")
        self.assertEqual(utils.format_cell(datetime(2026, 12, 12, 9, 30)), "2026-12-12 09:30")
        self.assertEqual(utils.format_cell(Decimal("1234.5")), "1,234.50")
        self.assertEqual(utils.format_cell(-0.0), "0.00")

        self.assertTrue(utils.money(12.5).endswith("12.50"))
        self.assertTrue(utils.money("  ").endswith("0.00"))
        with self.assertRaises(TypeError):
            utils.money(True)
        with self.assertRaises(ValueError):
            utils.money(float("nan"))

    def test_export_csv_and_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "nested" / "report.csv"
            count = exporters.export_csv(
                csv_path,
                ["ID", "Title", "Fine"],
                [[1, "Clean Code & <Tests>", Decimal("12.00")]],
            )
            self.assertEqual(count, 1)
            with open(csv_path, encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows, [["ID", "Title", "Fine"], ["1", "Clean Code & <Tests>", "12.00"]])

            pdf_path = Path(tmp) / "nested" / "report.pdf"
            pdf_count = exporters.export_pdf(
                pdf_path,
                "Test <Report> & Summary",
                ["ID", "Title", "Notes"],
                [[1, "Book\x00Title", "Line1\nLine2 & <tag>"]],
            )
            self.assertEqual(pdf_count, 1)
            self.assertTrue(pdf_path.is_file() and pdf_path.stat().st_size > 0)

            empty_pdf = Path(tmp) / "empty.pdf"
            self.assertEqual(exporters.export_pdf(empty_pdf, "Empty", ["ID"], []), 0)
            self.assertTrue(empty_pdf.is_file())

            with self.assertRaises(ValidationError):
                exporters.export_pdf(Path(tmp) / "bad.pdf", "Bad", [], [[1]])


if __name__ == "__main__":
    unittest.main()
