"""Web routes covering all 7 ER entities (Users, Categories, Books, Students, Issues, Returns, Fines)."""
from datetime import date, datetime, timedelta
from functools import wraps
from io import BytesIO
from pathlib import Path
import tempfile
import time
from urllib.parse import urlparse

from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)

import validators as check
from config.settings import APP_VERSION, DB_CONFIG, IS_RENDER, IS_VERCEL
from database import (
    BookRepo,
    CategoryRepo,
    DashboardRepo,
    Database,
    FineRepo,
    IssueRepo,
    ReportRepo,
    SettingsRepo,
    StudentRepo,
    UserRepo,
)
from exceptions import AppError
from exporters import export_csv, export_pdf
from utils import money

bp = Blueprint("lms", __name__)

MAX_LOGIN_ATTEMPTS = 5
LOCK_SECONDS = 30
_LOGIN_STATE: dict[tuple[str, str], dict] = {}
PAYMENT_METHODS = ["Cash", "UPI", "Card", "Online"]
ROLES = ["Admin", "Librarian"]
SEMESTERS = [str(n) for n in range(1, 11)]


def _current_user() -> dict | None:
    return session.get("user")


def _safe_next(target: str | None) -> str:
    if not target:
        return url_for("lms.dashboard")
    parsed = urlparse(target)
    if not parsed.scheme and not parsed.netloc and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("lms.dashboard")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not _current_user():
            return redirect(url_for("lms.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def _require_admin() -> dict:
    user = _current_user()
    if not user or user.get("role") != "Admin":
        abort(403, description="Administrator privileges are required for this action.")
    return user


# --------------------------------------------------------------------------
# Health & Auth
# --------------------------------------------------------------------------
@bp.route("/health")
def health():
    db_status = Database.health_check()
    platform = "vercel" if IS_VERCEL else ("render" if IS_RENDER else "local")
    payload = {
        "status": "ok" if db_status["ok"] else "degraded",
        "version": APP_VERSION,
        "platform": platform,
        "database": db_status,
    }
    return jsonify(payload), (200 if db_status["ok"] else 503)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if _current_user():
        return redirect(url_for("lms.dashboard"))

    error_msg = ""
    next_url = request.args.get("next") or request.form.get("next")
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        ip = request.remote_addr or "unknown"
        key = (ip, username.lower())
        state = _LOGIN_STATE.setdefault(key, {"failures": 0, "locked_until": 0.0})

        remaining = state["locked_until"] - time.time()
        if remaining > 0:
            error_msg = f"Too many failed attempts. Try again in {int(remaining) + 1} seconds."
        elif not username or not password:
            error_msg = "Please enter both username and password."
        else:
            try:
                user = UserRepo.authenticate(username, password)
            except AppError as exc:
                error_msg = str(exc)
            else:
                if user is None:
                    state["failures"] += 1
                    if state["failures"] >= MAX_LOGIN_ATTEMPTS:
                        state["locked_until"] = time.time() + LOCK_SECONDS
                        state["failures"] = 0
                        error_msg = f"Too many failed attempts. Locked for {LOCK_SECONDS} seconds."
                    else:
                        left = MAX_LOGIN_ATTEMPTS - state["failures"]
                        error_msg = f"Invalid username or password. ({left} attempts left)"
                else:
                    _LOGIN_STATE.pop(key, None)
                    csrf = session.get("_csrf_token")
                    session.clear()
                    if csrf:
                        session["_csrf_token"] = csrf
                    session["user"] = user
                    session.permanent = True
                    return redirect(_safe_next(next_url))

    return render_template("login.html", error_msg=error_msg, next_url=next_url or "")


@bp.route("/logout", methods=["POST"])
def logout():
    session.pop("user", None)
    flash("You have been signed out.", "info")
    return redirect(url_for("lms.login"))


# --------------------------------------------------------------------------
# Public Central Library OPAC & Student Self-Service Portal (LIBMAN style)
# --------------------------------------------------------------------------
@bp.route("/opac")
def opac():
    term = request.args.get("q", "").strip()
    cat_param = request.args.get("category", "").strip()
    cat_id = int(cat_param) if cat_param.isdigit() else None
    avail = request.args.get("availability", "all").strip().lower()
    year_param = request.args.get("year", "").strip()
    roll_query = request.args.get("roll", "").strip().upper()

    categories = CategoryRepo.all()
    all_books = BookRepo.list()
    rows = BookRepo.list(term, category_id=cat_id)
    if avail == "available":
        rows = [b for b in rows if int(b["available_quantity"]) > 0]
    elif avail == "out":
        rows = [b for b in rows if int(b["available_quantity"]) == 0]
    if year_param.isdigit():
        yr = int(year_param)
        rows = [b for b in rows if int(b["publication_year"]) == yr]

    new_arrivals = sorted(all_books, key=lambda b: int(b["book_id"]), reverse=True)[:4]
    years = sorted({int(b["publication_year"]) for b in all_books}, reverse=True)

    student_profile = None
    student_history_rows = []
    student_not_found = False
    if roll_query:
        student_profile = StudentRepo.get_by_roll(roll_query)
        if student_profile:
            student_history_rows = StudentRepo.history(student_profile["student_id"])
        else:
            student_not_found = True

    catalog_summary = {
        "titles": len(all_books),
        "copies": sum(int(b["total_quantity"]) for b in all_books),
        "available": sum(int(b["available_quantity"]) for b in all_books),
        "categories": len(categories),
    }
    return render_template(
        "opac.html",
        page_title="Central Library OPAC",
        page_subtitle="Online Public Access Catalogue & Student Borrowing Lookup",
        books=rows,
        categories=categories,
        years=years,
        new_arrivals=new_arrivals,
        catalog_summary=catalog_summary,
        q=term,
        selected_category=cat_id,
        availability=avail,
        selected_year=year_param,
        roll_query=roll_query,
        student_profile=student_profile,
        student_history=student_history_rows,
        student_not_found=student_not_found,
    )


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------
@bp.route("/")
@login_required
def dashboard():
    stats = DashboardRepo.stats()
    categories = DashboardRepo.category_distribution()
    monthly = DashboardRepo.monthly_activity(6)
    recent = DashboardRepo.recent_activity(10)
    return render_template(
        "dashboard.html",
        active_nav="dashboard",
        page_title="Dashboard",
        page_subtitle="Live overview of inventory, circulation, students and fines",
        stats=stats,
        categories=categories,
        monthly=monthly,
        recent=recent,
    )


# --------------------------------------------------------------------------
# Books & Categories
# --------------------------------------------------------------------------
@bp.route("/books", methods=["GET", "POST"])
@login_required
def books():
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action in ("add", "update"):
                data = {
                    "isbn": check.isbn(request.form.get("isbn", "")),
                    "title": check.required(request.form.get("title", ""), "Title"),
                    "author": check.required(request.form.get("author", ""), "Author", 150),
                    "publisher": check.optional(request.form.get("publisher", ""), "Publisher", 150) or None,
                    "category_id": check.integer(request.form.get("category_id", ""), "Category", 1),
                    "publication_year": check.publication_year(request.form.get("publication_year", "")),
                    "total_quantity": check.integer(request.form.get("total_quantity", ""), "Total quantity", 0, 100000),
                }
                if action == "add":
                    BookRepo.add(data)
                    flash(f"Book '{data['title']}' added.", "success")
                else:
                    book_id = check.integer(request.form.get("book_id", ""), "Book ID", 1)
                    BookRepo.update(book_id, data)
                    flash(f"Book '{data['title']}' updated.", "success")
            elif action == "delete":
                book_id = check.integer(request.form.get("book_id", ""), "Book ID", 1)
                BookRepo.delete(book_id)
                flash("Book deleted.", "success")
            elif action == "cat_add":
                name = check.required(request.form.get("category_name", ""), "Category name", 80)
                CategoryRepo.add(name)
                flash(f"Category '{name}' added.", "success")
            elif action == "cat_rename":
                cat_id = check.integer(request.form.get("category_id", ""), "Category ID", 1)
                name = check.required(request.form.get("category_name", ""), "Category name", 80)
                CategoryRepo.rename(cat_id, name)
                flash(f"Category renamed to '{name}'.", "success")
            elif action == "cat_delete":
                cat_id = check.integer(request.form.get("category_id", ""), "Category ID", 1)
                CategoryRepo.delete(cat_id)
                flash("Category deleted.", "success")
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.books", q=request.args.get("q", ""), category=request.args.get("category", "")))

    term = request.args.get("q", "").strip()
    cat_param = request.args.get("category", "").strip()
    cat_id = int(cat_param) if cat_param.isdigit() else None
    avail = request.args.get("availability", "all").strip().lower()
    categories = CategoryRepo.all()
    rows = BookRepo.list(term, category_id=cat_id)
    if avail == "available":
        rows = [b for b in rows if int(b["available_quantity"]) > 0]
    elif avail == "out":
        rows = [b for b in rows if int(b["available_quantity"]) == 0]
    all_books = BookRepo.list() if (term or cat_id is not None or avail != "all") else rows
    summary = {
        "titles": len(all_books),
        "copies": sum(int(b["total_quantity"]) for b in all_books),
        "available": sum(int(b["available_quantity"]) for b in all_books),
        "out_of_stock": sum(1 for b in all_books if int(b["available_quantity"]) == 0),
        "categories": len(categories),
    }
    return render_template(
        "books.html",
        active_nav="books",
        page_title="Books & Categories",
        page_subtitle="Manage library catalog, ISBN inventory and category classification",
        books=rows,
        categories=categories,
        summary=summary,
        q=term,
        selected_category=cat_id,
        availability=avail,
    )


# --------------------------------------------------------------------------
# Students
# --------------------------------------------------------------------------
@bp.route("/students", methods=["GET", "POST"])
@login_required
def students():
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action in ("add", "update"):
                data = {
                    "full_name": check.required(request.form.get("full_name", ""), "Full name", 100),
                    "roll_number": check.roll_number(request.form.get("roll_number", "")),
                    "department": check.required(request.form.get("department", ""), "Department", 100),
                    "course": check.required(request.form.get("course", ""), "Course", 100),
                    "semester": check.integer(request.form.get("semester", ""), "Semester", 1, 12),
                    "phone": check.phone(request.form.get("phone", "")),
                    "email": check.email(request.form.get("email", "")),
                }
                if action == "add":
                    StudentRepo.add(data)
                    flash(f"Student '{data['full_name']}' registered.", "success")
                else:
                    student_id = check.integer(request.form.get("student_id", ""), "Student ID", 1)
                    StudentRepo.update(student_id, data)
                    flash("Student details updated.", "success")
            elif action == "delete":
                student_id = check.integer(request.form.get("student_id", ""), "Student ID", 1)
                StudentRepo.delete(student_id)
                flash("Student deleted.", "success")
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.students", q=request.args.get("q", "")))

    term = request.args.get("q", "").strip()
    rows = StudentRepo.list(term)
    all_rows = StudentRepo.list() if term else rows
    summary = {
        "total": len(all_rows),
        "active": sum(1 for r in all_rows if r["borrowed"] > 0),
        "books_out": sum(int(r["borrowed"]) for r in all_rows),
    }
    return render_template(
        "students.html",
        active_nav="students",
        page_title="Students",
        page_subtitle="Register students, manage academic profiles and inspect borrowing history",
        students=rows,
        summary=summary,
        semesters=SEMESTERS,
        q=term,
    )


@bp.route("/students/<int:student_id>/history")
@login_required
def student_history(student_id: int):
    student = StudentRepo.get_by_id(student_id)
    if not student:
        abort(404)
    history = StudentRepo.history(student_id)
    return render_template(
        "student_history.html",
        active_nav="students",
        page_title=f"Borrowing History — {student['full_name']}",
        page_subtitle=f"{student['roll_number']} • {student['department']} ({student['course']}, Sem {student['semester']})",
        student=student,
        history=history,
    )


# --------------------------------------------------------------------------
# Issue & Return
# --------------------------------------------------------------------------
@bp.route("/issue", methods=["GET", "POST"])
@login_required
def issue_books():
    if request.method == "POST":
        try:
            student_id = check.integer(request.form.get("student_id", ""), "Student", 1)
            book_id = check.integer(request.form.get("book_id", ""), "Book", 1)
            result = IssueRepo.issue_book(student_id, book_id, _current_user()["user_id"])
            flash(
                f"Issued '{result['title']}' to {result['student']} (Issue #{result['issue_id']}, due {result['due_date']}).",
                "success",
            )
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.issue_books"))

    settings = SettingsRepo.get_all()
    loan_days = int(settings["loan_period_days"])
    today = date.today()
    due_date = today + timedelta(days=loan_days)
    return render_template(
        "issue.html",
        active_nav="issue",
        page_title="Issue Books",
        page_subtitle="Create a new issue record linking a student, book and issuing staff member",
        students=StudentRepo.list(),
        books=BookRepo.list(),
        issued=IssueRepo.list_issued(),
        settings=settings,
        today=today,
        due_date=due_date,
    )


@bp.route("/returns", methods=["GET", "POST"])
@login_required
def return_books():
    if request.method == "POST":
        try:
            issue_id = check.integer(request.form.get("issue_id", ""), "Issue ID", 1)
            result = IssueRepo.return_book(issue_id, _current_user()["user_id"])
            msg = f"Book returned on {result['return_date']} (Return #{result['return_id']})."
            if result["fine"] > 0:
                msg += f" Overdue by {result['days_overdue']} day(s); fine {money(result['fine'])} recorded."
            flash(msg, "success")
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.return_books", q=request.args.get("q", ""), tab=request.args.get("tab", "process")))

    term = request.args.get("q", "").strip()
    tab = request.args.get("tab", "process")
    issued_rows = IssueRepo.list_issued(term)
    returns_rows = IssueRepo.list_returns(term)
    history_rows = IssueRepo.list_history(term)
    all_issued = IssueRepo.list_issued() if term else issued_rows
    all_returns = IssueRepo.list_returns() if term else returns_rows
    summary = {
        "issued": len(all_issued),
        "overdue": sum(1 for r in all_issued if r["days_overdue"] > 0),
        "returns": len(all_returns),
    }
    return render_template(
        "returns.html",
        active_nav="returns",
        page_title="Return Books",
        page_subtitle="Process book returns, inspect the returns ledger and audit issue history",
        issued=issued_rows,
        returns_rows=returns_rows,
        history=history_rows,
        summary=summary,
        q=term,
        tab=tab,
    )


# --------------------------------------------------------------------------
# Fines
# --------------------------------------------------------------------------
@bp.route("/fines", methods=["GET", "POST"])
@login_required
def fines():
    if request.method == "POST":
        try:
            fine_id = check.integer(request.form.get("fine_id", ""), "Fine ID", 1)
            method = check.required(request.form.get("payment_method", ""), "Payment method", 20)
            if method not in PAYMENT_METHODS:
                raise check.ValidationError("Select a valid payment method.")
            FineRepo.record_payment(fine_id, method, _current_user()["user_id"])
            flash(f"Fine #{fine_id} payment recorded ({method}).", "success")
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.fines", q=request.args.get("q", ""), tab=request.args.get("tab", "pending")))

    term = request.args.get("q", "").strip()
    tab = request.args.get("tab", "pending")
    return render_template(
        "fines.html",
        active_nav="fines",
        page_title="Fine Management",
        page_subtitle="Settle pending fines, audit payment receipts and monitor accruing overdue charges",
        summary=FineRepo.summary(),
        pending=FineRepo.by_status("Pending", term),
        paid=FineRepo.by_status("Paid", term),
        overdue=IssueRepo.list_issued(term, overdue_only=True),
        methods=PAYMENT_METHODS,
        q=term,
        tab=tab,
    )


# --------------------------------------------------------------------------
# Reports & Export (in-memory / temp dir streaming for Vercel & Render)
# --------------------------------------------------------------------------
@bp.route("/reports")
@login_required
def reports():
    key = request.args.get("type", "all_books")
    if key not in ReportRepo.REPORTS:
        key = "all_books"
    student_param = request.args.get("student_id", "").strip()
    student_id = int(student_param) if student_param.isdigit() else None
    students_list = Database.fetch_all("SELECT student_id, roll_number, full_name FROM students ORDER BY full_name")
    columns, rows, error_msg = [], [], ""
    if request.args.get("run") == "1":
        try:
            columns, rows = ReportRepo.run(key, student_id)
        except AppError as exc:
            error_msg = str(exc)

    return render_template(
        "reports.html",
        active_nav="reports",
        page_title="Reports",
        page_subtitle="Generate analytical reports across all entities and export to CSV or PDF",
        report_types=ReportRepo.REPORTS,
        selected_type=key,
        students=students_list,
        selected_student=student_id,
        columns=columns,
        rows=rows,
        error_msg=error_msg,
    )


@bp.route("/reports/export")
@login_required
def export_report():
    key = request.args.get("type", "all_books")
    kind = request.args.get("format", "csv").lower()
    if key not in ReportRepo.REPORTS or kind not in ("csv", "pdf"):
        abort(400, description="Invalid report type or export format.")

    student_param = request.args.get("student_id", "").strip()
    student_id = int(student_param) if student_param.isdigit() else None
    try:
        columns, rows = ReportRepo.run(key, student_id)
    except AppError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("lms.reports", type=key, student_id=student_param))

    filename = f"{key}_{datetime.now():%Y%m%d_%H%M}.{kind}"
    with tempfile.TemporaryDirectory() as tmp:
        out_path = Path(tmp) / filename
        if kind == "csv":
            export_csv(out_path, columns, rows)
            mimetype = "text/csv; charset=utf-8"
        else:
            export_pdf(out_path, ReportRepo.REPORTS[key], columns, rows)
            mimetype = "application/pdf"
        payload = BytesIO(out_path.read_bytes())

    return send_file(payload, mimetype=mimetype, as_attachment=True, download_name=filename)


# --------------------------------------------------------------------------
# Users & Staff (`users` entity)
# --------------------------------------------------------------------------
@bp.route("/users", methods=["GET", "POST"])
@login_required
def users():
    if request.method == "POST":
        actor = _require_admin()
        action = request.form.get("action", "")
        try:
            if action == "add":
                data = {
                    "full_name": check.required(request.form.get("full_name", ""), "Full name", 100),
                    "username": check.username(request.form.get("username", "")),
                    "role": request.form.get("role") if request.form.get("role") in ROLES else "Librarian",
                    "password": check.password_strength(request.form.get("password", "")),
                }
                UserRepo.add(data)
                flash(f"Staff account '{data['username']}' ({data['role']}) created.", "success")
            elif action == "update":
                user_id = check.integer(request.form.get("user_id", ""), "User ID", 1)
                data = {
                    "full_name": check.required(request.form.get("full_name", ""), "Full name", 100),
                    "username": check.username(request.form.get("username", "")),
                    "role": request.form.get("role") if request.form.get("role") in ROLES else "Librarian",
                }
                UserRepo.update(user_id, data)
                flash(f"User '{data['username']}' updated.", "success")
            elif action == "reset_password":
                user_id = check.integer(request.form.get("user_id", ""), "User ID", 1)
                pw = check.password_strength(request.form.get("new_password", ""))
                if pw != request.form.get("confirm_password", ""):
                    raise check.ValidationError("Passwords do not match.")
                UserRepo.reset_password(user_id, pw)
                flash("User password reset successfully.", "success")
            elif action == "delete":
                user_id = check.integer(request.form.get("user_id", ""), "User ID", 1)
                UserRepo.delete(user_id, actor["user_id"])
                flash("Staff account deleted.", "success")
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.users", q=request.args.get("q", "")))

    term = request.args.get("q", "").strip()
    rows = UserRepo.list(term)
    all_rows = UserRepo.list() if term else rows
    summary = {
        "total": len(all_rows),
        "admins": sum(1 for r in all_rows if r["role"] == "Admin"),
        "librarians": sum(1 for r in all_rows if r["role"] == "Librarian"),
    }
    return render_template(
        "users.html",
        active_nav="users",
        page_title="Users & Staff",
        page_subtitle="Manage Admin and Librarian accounts and view their transaction activity",
        users=rows,
        summary=summary,
        roles=ROLES,
        q=term,
    )


# --------------------------------------------------------------------------
# Settings & Global Search
# --------------------------------------------------------------------------
@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        action = request.form.get("action", "")
        try:
            if action == "rules":
                fine = check.decimal_number(request.form.get("fine_per_day", ""), "Fine per day", 0, 10000)
                loan = check.integer(request.form.get("loan_period_days", ""), "Loan period", 1, 365)
                maximum = check.integer(request.form.get("max_books_per_student", ""), "Maximum books", 1, 50)
                SettingsRepo.set_many({
                    "fine_per_day": f"{fine:.2f}",
                    "loan_period_days": loan,
                    "max_books_per_student": maximum,
                })
                flash("Library circulation rules saved.", "success")
            elif action == "password":
                new_pw = check.password_strength(request.form.get("new_password", ""))
                if new_pw != request.form.get("confirm_password", ""):
                    raise check.ValidationError("The new passwords do not match.")
                UserRepo.change_password(_current_user()["user_id"], request.form.get("current_password", ""), new_pw)
                flash("Password updated successfully.", "success")
        except AppError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("lms.settings"))

    return render_template(
        "settings.html",
        active_nav="settings",
        page_title="Settings",
        page_subtitle="Circulation rules, account security and ER schema reference",
        settings=SettingsRepo.get_all(),
        db_name=DB_CONFIG["database"],
        db_host=DB_CONFIG["host"],
        db_port=DB_CONFIG["port"],
    )


@bp.route("/search")
@login_required
def search():
    term = request.args.get("q", "").strip()
    books_rows = BookRepo.list(term) if term else []
    students_rows = StudentRepo.list(term) if term else []
    issued_rows = IssueRepo.list_issued(term) if term else []
    return render_template(
        "search.html",
        active_nav="search",
        page_title="Search Results",
        page_subtitle="Unified lookup across Books, Students and Active Issue Records",
        q=term,
        books=books_rows,
        students=students_rows,
        issued=issued_rows,
    )
