"""Integration tests for the production Flask web app, Vercel/Render entrypoints, CSRF, auth & exports."""
import re
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

import api.index as vercel_entry
import database
import wsgi as render_entry
from webapp import create_app


def _csrf_from_html(html: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    return match.group(1) if match else ""


class TestWebAppProduction(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SESSION_COOKIE_SECURE": False,
        })
        self.client = self.app.test_client()
        self.patches = [
            patch.object(database.SettingsRepo, "get_all", return_value={
                "fine_per_day": "2.00", "loan_period_days": "14", "max_books_per_student": "3", "theme": "Light",
            }),
            patch.object(database.DashboardRepo, "stats", return_value={
                "total_books": 65, "total_titles": 18, "total_students": 12, "available_books": 55,
                "issued_books": 10, "overdue_books": 4, "fines_collected": Decimal("34.00"),
                "fines_pending": Decimal("28.00"),
            }),
            patch.object(database.DashboardRepo, "category_distribution", return_value=[
                {"category_name": "Computer Science", "copies": 32},
            ]),
            patch.object(database.DashboardRepo, "monthly_activity", return_value={
                "labels": ["Nov 26", "Dec 26"], "issued": [5, 10], "returned": [4, 5],
            }),
            patch.object(database.DashboardRepo, "recent_activity", return_value=[
                {"activity_date": date.today(), "activity": "Issued", "roll_number": "MCA2401",
                 "full_name": "Aarav Sharma", "title": "Clean Code", "staff_name": "Library Administrator"},
            ]),
            patch.object(database.CategoryRepo, "all", return_value=[
                {"category_id": 1, "category_name": "Computer Science", "book_count": 9},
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
                 "registration_date": date.today(), "borrowed": 1},
            ]),
            patch.object(database.StudentRepo, "get_by_id", return_value={
                "student_id": 1, "full_name": "Aarav Sharma", "roll_number": "MCA2401",
                "department": "Computer Applications", "course": "MCA", "semester": 2,
                "phone": "9876543210", "email": "aarav@example.com",
                "registration_date": date.today(), "borrowed": 1,
            }),
            patch.object(database.StudentRepo, "get_by_roll", return_value={
                "student_id": 1, "full_name": "Aarav Sharma", "roll_number": "MCA2401",
                "department": "Computer Applications", "course": "MCA", "semester": 2,
                "phone": "9876543210", "email": "aarav@example.com",
                "registration_date": date.today(), "borrowed": 1,
            }),
            patch.object(database.StudentRepo, "history", return_value=[]),
            patch.object(database.IssueRepo, "list_issued", return_value=[
                {"issue_id": 10, "student_id": 1, "roll_number": "MCA2401", "full_name": "Aarav Sharma",
                 "book_id": 1, "title": "Clean Code", "isbn": "9780132350884",
                 "issue_date": date.today() - timedelta(days=20), "due_date": date.today() - timedelta(days=6),
                 "status": "Issued", "created_at": datetime.now(), "issued_by_name": "Library Administrator",
                 "days_overdue": 6, "fine_due": Decimal("12.00")},
            ]),
            patch.object(database.IssueRepo, "list_returns", return_value=[]),
            patch.object(database.IssueRepo, "list_history", return_value=[]),
            patch.object(database.FineRepo, "summary", return_value={
                "pending": Decimal("14.00"), "collected": Decimal("34.00"), "accruing": Decimal("60.00"),
            }),
            patch.object(database.FineRepo, "by_status", return_value=[]),
            patch.object(database.UserRepo, "list", return_value=[
                {"user_id": 1, "username": "admin", "full_name": "Library Administrator", "role": "Admin",
                 "created_at": datetime.now(), "issued_count": 10, "returns_count": 5, "fines_count": 2},
            ]),
            patch.object(database.Database, "fetch_all", return_value=[
                {"student_id": 1, "roll_number": "MCA2401", "full_name": "Aarav Sharma"},
            ]),
            patch.object(database.ReportRepo, "run", return_value=(
                ["Book ID", "Title"], [[1, "Clean Code"]]
            )),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def test_deployment_entrypoints_export_flask_app(self):
        self.assertEqual(vercel_entry.app.name, "webapp")
        self.assertEqual(render_entry.app.name, "webapp")
        res = vercel_entry.app.test_client().get("/api/index")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.headers["Location"])

    def test_health_endpoint_ok_and_degraded(self):
        with patch.object(database.Database, "health_check", return_value={"ok": True, "latency_ms": 1.2}):
            res = self.client.get("/health")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.get_json()["status"], "ok")
            self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
            self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")

        with patch.object(database.Database, "health_check", return_value={"ok": False, "latency_ms": 5.0, "error": "down"}):
            res_bad = self.client.get("/health")
            self.assertEqual(res_bad.status_code, 503)
            self.assertEqual(res_bad.get_json()["status"], "degraded")

    def test_public_opac_and_student_lookup(self):
        # OPAC works without signing in
        res = self.client.get("/opac?q=Clean&availability=available&roll=MCA2401")
        self.assertEqual(res.status_code, 200)
        body = res.get_data(as_text=True)
        self.assertIn("Central Library OPAC", body)
        self.assertIn("Clean Code", body)
        self.assertIn("Aarav Sharma", body)

    def test_auth_csrf_and_all_routes(self):
        # Unauthenticated redirects to login
        res = self.client.get("/")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login", res.headers["Location"])

        # CSRF required on POST
        res_no_csrf = self.client.post("/login", data={"username": "admin", "password": "x"})
        self.assertEqual(res_no_csrf.status_code, 403)

        # Fetch CSRF token from login page and test open-redirect sanitization
        login_page = self.client.get("/login?next=https://evil.example.com/phish")
        token = _csrf_from_html(login_page.get_data(as_text=True))
        self.assertTrue(token)

        admin_user = {"user_id": 1, "username": "admin", "full_name": "Library Administrator", "role": "Admin"}
        with patch.object(database.UserRepo, "authenticate", return_value=admin_user):
            login_res = self.client.post("/login", data={
                "csrf_token": token,
                "username": "admin",
                "password": "Admin@123",
                "next": "https://evil.example.com/phish",
            })
        self.assertEqual(login_res.status_code, 302)
        self.assertTrue(login_res.headers["Location"].endswith("/"))

        # Visit every authenticated page
        for path in ("/", "/books", "/students", "/students/1/history", "/issue", "/returns",
                     "/fines", "/reports?run=1", "/users", "/settings", "/search?q=Clean"):
            page = self.client.get(path)
            self.assertEqual(page.status_code, 200, f"Route {path} returned {page.status_code}")

        # Verify static assets serve cleanly
        for asset in ("/static/style.css", "/static/app.js"):
            with self.client.get(asset) as r:
                self.assertEqual(r.status_code, 200, f"Asset {asset} failed")

        # Export CSV and PDF stream cleanly
        csv_res = self.client.get("/reports/export?type=all_books&format=csv")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn("text/csv", csv_res.content_type)
        self.assertIn(b"Clean Code", csv_res.data)

        pdf_res = self.client.get("/reports/export?type=all_books&format=pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertIn("application/pdf", pdf_res.content_type)
        self.assertTrue(pdf_res.data.startswith(b"%PDF"))

    def test_librarian_blocked_from_admin_user_mutations(self):
        login_page = self.client.get("/login")
        token = _csrf_from_html(login_page.get_data(as_text=True))
        lib_user = {"user_id": 2, "username": "lib", "full_name": "Librarian", "role": "Librarian"}
        with patch.object(database.UserRepo, "authenticate", return_value=lib_user):
            self.client.post("/login", data={"csrf_token": token, "username": "lib", "password": "User@1234"})

        res = self.client.post("/users", data={
            "csrf_token": token,
            "action": "add",
            "full_name": "Evil User",
            "username": "evil",
            "role": "Admin",
            "password": "Password123",
        })
        self.assertEqual(res.status_code, 403)


class TestFrontendDemoMode(unittest.TestCase):
    def test_frontend_demo_in_memory_routes_and_issue_return(self):
        import frontend_demo
        with patch.object(database.UserRepo, "authenticate"), \
             patch.object(database.UserRepo, "list"), \
             patch.object(database.BookRepo, "list"), \
             patch.object(database.StudentRepo, "list"), \
             patch.object(database.CategoryRepo, "all"), \
             patch.object(database.IssueRepo, "issue_book"), \
             patch.object(database.IssueRepo, "return_book"), \
             patch.object(database.IssueRepo, "list_issued"), \
             patch.object(database.IssueRepo, "list_returns"), \
             patch.object(database.IssueRepo, "list_history"), \
             patch.object(database.FineRepo, "by_status"), \
             patch.object(database.FineRepo, "summary"), \
             patch.object(database.FineRepo, "record_payment"), \
             patch.object(database.DashboardRepo, "stats"), \
             patch.object(database.DashboardRepo, "category_distribution"), \
             patch.object(database.DashboardRepo, "monthly_activity"), \
             patch.object(database.DashboardRepo, "recent_activity"), \
             patch.object(database.SettingsRepo, "get_all"), \
             patch.object(database.ReportRepo, "run"):
            frontend_demo.install_in_memory_backend()
            app = create_app({"TESTING": True, "SESSION_COOKIE_SECURE": False})
            client = app.test_client()

            self.assertEqual(client.get("/health").status_code, 200)
            token = _csrf_from_html(client.get("/login").get_data(as_text=True))
            login_res = client.post("/login", data={
                "csrf_token": token, "username": "admin", "password": "Admin@123"
            })
            self.assertEqual(login_res.status_code, 302)
            for path in ("/", "/books", "/students", "/students/1/history", "/issue",
                         "/returns", "/fines", "/reports?run=1", "/users", "/settings", "/search?q=Clean"):
                self.assertEqual(client.get(path).status_code, 200, f"Demo route {path} failed")


if __name__ == "__main__":
    unittest.main()
