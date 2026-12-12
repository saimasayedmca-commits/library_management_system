"""Headless CustomTkinter UI tests covering all pages, roles, theme switching, and dialogs."""
import importlib.util
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

HAS_CTK = importlib.util.find_spec("customtkinter") is not None and importlib.util.find_spec("matplotlib") is not None

if HAS_CTK:
    import customtkinter as ctk
    import main as app_main
    from modules.books import CategoryDialog
    from modules.login import LoginFrame
    from modules.students import HistoryDialog
    from modules.users import ResetPasswordDialog

import database
from security import Session


def _repo_patches():
    return [
        patch.object(database.SettingsRepo, "get_all", return_value={
            "fine_per_day": "2.00", "loan_period_days": "14", "max_books_per_student": "3", "theme": "Light",
        }),
        patch.object(database.SettingsRepo, "set_many", return_value=None),
        patch.object(database.DashboardRepo, "stats", return_value={
            "total_books": 65, "total_titles": 18, "total_students": 12, "available_books": 55,
            "issued_books": 10, "overdue_books": 4, "fines_collected": Decimal("34.00"),
            "fines_pending": Decimal("28.00"),
        }),
        patch.object(database.DashboardRepo, "category_distribution", return_value=[
            {"category_name": "Computer Science", "copies": 32},
            {"category_name": "Mathematics", "copies": 7},
        ]),
        patch.object(database.DashboardRepo, "monthly_activity", return_value={
            "labels": ["Jul 26", "Aug 26", "Sep 26", "Oct 26", "Nov 26", "Dec 26"],
            "issued": [2, 4, 3, 6, 5, 10],
            "returned": [1, 3, 2, 4, 4, 5],
        }),
        patch.object(database.DashboardRepo, "recent_activity", return_value=[
            {"activity_date": date.today(), "activity": "Issued", "roll_number": "MCA2401",
             "full_name": "Aarav Sharma", "title": "Clean Code", "staff_name": "Library Administrator", "ref": 1},
        ]),
        patch.object(database.CategoryRepo, "all", return_value=[
            {"category_id": 1, "category_name": "Computer Science", "book_count": 9},
            {"category_id": 2, "category_name": "Mathematics", "book_count": 2},
        ]),
        patch.object(database.BookRepo, "list", return_value=[
            {"book_id": 1, "isbn": "9780132350884", "title": "Clean Code", "author": "Robert C. Martin",
             "publisher": "Prentice Hall", "category_id": 1, "category_name": "Computer Science",
             "publication_year": 2008, "total_quantity": 4, "available_quantity": 3},
        ]),
        patch.object(database.StudentRepo, "list", return_value=[
            {"student_id": 1, "full_name": "Aarav Sharma", "roll_number": "MCA2401",
             "department": "Computer Applications", "course": "MCA", "semester": 2,
             "phone": "9876543210", "email": "aarav@example.com",
             "registration_date": date.today(), "borrowed": 2},
        ]),
        patch.object(database.StudentRepo, "history", return_value=[
            {"issue_id": 1, "title": "Clean Code", "isbn": "9780132350884",
             "issue_date": date.today() - timedelta(days=20), "due_date": date.today() - timedelta(days=6),
             "return_date": None, "status": "Issued", "days_overdue": 6, "fine_amount": None, "fine_status": None},
        ]),
        patch.object(database.IssueRepo, "list_issued", return_value=[
            {"issue_id": 10, "student_id": 1, "roll_number": "MCA2401", "full_name": "Aarav Sharma",
             "book_id": 2, "title": "Clean Code", "isbn": "9780132350884",
             "issue_date": date.today() - timedelta(days=20), "due_date": date.today() - timedelta(days=6),
             "status": "Issued", "created_at": datetime.now(), "issued_by_name": "Library Administrator",
             "days_overdue": 6, "fine_due": Decimal("12.00")},
        ]),
        patch.object(database.IssueRepo, "list_returns", return_value=[
            {"return_id": 2, "issue_id": 2, "roll_number": "MCA2402", "full_name": "Priya Nair",
             "title": "Introduction to Algorithms", "isbn": "9780262033848",
             "issue_date": date.today() - timedelta(days=35), "due_date": date.today() - timedelta(days=21),
             "return_date": date.today() - timedelta(days=15), "days_overdue": 6,
             "fine_amount": Decimal("12.00"), "processed_by_name": "Library Administrator",
             "created_at": datetime.now(), "fine_status": "Paid"},
        ]),
        patch.object(database.IssueRepo, "list_history", return_value=[
            {"issue_id": 10, "return_id": None, "roll_number": "MCA2401", "full_name": "Aarav Sharma",
             "title": "Clean Code", "isbn": "9780132350884", "issue_date": date.today(),
             "due_date": date.today(), "return_date": None, "status": "Issued",
             "issued_by_name": "Library Administrator", "processed_by_name": "",
             "days_overdue": 6, "fine_amount": Decimal("12.00")},
        ]),
        patch.object(database.FineRepo, "summary", return_value={
            "pending": Decimal("14.00"), "collected": Decimal("34.00"), "accruing": Decimal("60.00"),
        }),
        patch.object(database.FineRepo, "by_status", return_value=[
            {"fine_id": 1, "return_id": 2, "roll_number": "MCA2402", "full_name": "Priya Nair",
             "title": "Introduction to Algorithms", "due_date": date.today(), "return_date": date.today(),
             "days_overdue": 6, "amount": Decimal("12.00"), "status": "Paid",
             "payment_date": datetime.now(), "payment_method": "UPI",
             "collected_by_name": "Library Administrator"},
        ]),
        patch.object(database.UserRepo, "list", return_value=[
            {"user_id": 1, "username": "admin", "full_name": "Library Administrator", "role": "Admin",
             "created_at": datetime.now(), "issued_count": 18, "returns_count": 8, "fines_count": 3},
        ]),
        patch.object(database.Database, "fetch_all", return_value=[
            {"student_id": 1, "roll_number": "MCA2401", "full_name": "Aarav Sharma"},
        ]),
    ]


@unittest.skipUnless(HAS_CTK, "Desktop GUI dependencies (customtkinter/matplotlib) not installed")
class TestUIAllPagesAndDialogs(unittest.TestCase):
    def setUp(self):
        self.patches = _repo_patches()
        for p in self.patches:
            p.start()
        self.root = ctk.CTk()
        self.root.geometry("1160x700")
        self.root.withdraw()

    def tearDown(self):
        Session.logout()
        self.root.destroy()
        for p in reversed(self.patches):
            p.stop()

    def test_login_main_layout_all_pages_and_dialogs(self):
        login = LoginFrame(self.root, lambda _u: None)
        login.pack(fill="both", expand=True)
        login.update_idletasks()
        login.destroy()

        Session.login({"user_id": 1, "username": "admin", "full_name": "Library Administrator", "role": "Admin"})
        layout = app_main.MainLayout(self.root, lambda force=False: None)
        layout.pack(fill="both", expand=True)

        for page_name in app_main.PAGE_CLASSES:
            layout.navigate(page_name, query="Clean" if page_name == "Search" else None)
            layout.update_idletasks()
            self.assertEqual(layout.current, page_name)

        # Verify Librarian read-only state on Users & Staff page
        Session.login({"user_id": 2, "username": "lib", "full_name": "Librarian User", "role": "Librarian"})
        layout.navigate("Users & Staff")
        layout.update_idletasks()
        users_page = layout.pages["Users & Staff"]
        self.assertEqual(users_page.btn_add.cget("state"), "disabled")

        # Toggle theme Light -> Dark -> Light
        layout._toggle_theme()
        layout.update_idletasks()
        layout._toggle_theme()
        layout.update_idletasks()

        # Dialogs
        d1 = CategoryDialog(layout, lambda: None)
        d1.update_idletasks()
        d1.destroy()
        d2 = HistoryDialog(layout, database.StudentRepo.list()[0])
        d2.update_idletasks()
        d2.destroy()
        d3 = ResetPasswordDialog(layout, database.UserRepo.list()[0])
        d3.update_idletasks()
        d3.destroy()


if __name__ == "__main__":
    unittest.main()
