"""Issue Books (`issue_records`) and Return Books (`returns`) pages."""
from datetime import date, timedelta

import customtkinter as ctk

from config.settings import COLORS
from database import BookRepo, IssueRepo, SettingsRepo, StudentRepo
from modules.widgets import (Badge, DataTable, MiniStat, Page, SearchBar, bind_wrap, confirm, font,
                             handle_errors, info, make_button, make_panel, make_tabs, panel_title,
                             warn)
from security import Session
from utils import money


class IssuePage(Page):
    title = "Issue Books"
    subtitle = "Create a new issue record linking a student, book and issuing staff member"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.student = None
        self.book = None
        self.grid_columnconfigure((0, 1), weight=1, uniform="pick")
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # ---- 1. Student picker ----
        left = make_panel(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        h1 = ctk.CTkFrame(left, fg_color="transparent")
        h1.pack(fill="x", padx=16, pady=(12, 4))
        panel_title(h1, "1. Select Student").pack(side="left")
        self.student_badge = Badge(h1, "None selected", "neutral")
        self.student_badge.pack(side="right")

        self.student_search = SearchBar(left, "Search name or roll number...", self._load_students, width=240)
        self.student_search.pack(anchor="w", padx=16, pady=6)
        self.students = DataTable(
            left,
            [("roll_number", "Roll No", 85), ("full_name", "Name", 155), ("course", "Course", 85),
             ("semester", "Sem", 45), ("borrowed", "Books Out", 75)],
            height=4, on_select=self._pick_student,
        )
        self.students.pack(fill="both", expand=True, padx=14, pady=(2, 12))

        # ---- 2. Book picker ----
        right = make_panel(self)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        h2 = ctk.CTkFrame(right, fg_color="transparent")
        h2.pack(fill="x", padx=16, pady=(12, 4))
        panel_title(h2, "2. Select Book").pack(side="left")
        self.book_badge = Badge(h2, "None selected", "neutral")
        self.book_badge.pack(side="right")

        self.book_search = SearchBar(right, "Search title, author or ISBN...", self._load_books, width=240)
        self.book_search.pack(anchor="w", padx=16, pady=6)
        self.books = DataTable(
            right,
            [("isbn", "ISBN", 110), ("title", "Title", 185), ("author", "Author", 120),
             ("available_quantity", "Available", 70)],
            height=4, on_select=self._pick_book,
            tag_rule=lambda r: "danger" if r["available_quantity"] == 0 else None,
        )
        self.books.pack(fill="both", expand=True, padx=14, pady=(2, 12))

        # ---- 3. Transaction preview + CTA ----
        summary = make_panel(self)
        summary.grid(row=1, column=0, columnspan=2, sticky="ew", pady=10)
        summary.grid_columnconfigure(0, weight=1)

        info_box = ctk.CTkFrame(summary, fg_color="transparent")
        info_box.grid(row=0, column=0, sticky="ew", padx=18, pady=10)
        ctk.CTkLabel(info_box, text="3. Issue Record Preview", font=font(13, "bold"),
                     text_color=COLORS["primary"], anchor="w").pack(fill="x")
        self.summary_label = ctk.CTkLabel(info_box, text="", font=font(13), justify="left", anchor="w",
                                          text_color=COLORS["text"])
        self.summary_label.pack(fill="x", pady=(3, 0))
        bind_wrap(info_box, self.summary_label, pad=10, min_width=240)

        make_button(summary, "Confirm & Issue Book", self._issue, "success", width=185, height=42).grid(
            row=0, column=1, padx=18)

        # ---- 4. Currently issued list ----
        bottom = make_panel(self)
        bottom.grid(row=2, column=0, columnspan=2, sticky="nsew")
        bh = ctk.CTkFrame(bottom, fg_color="transparent")
        bh.pack(fill="x", padx=16, pady=(10, 4))
        panel_title(bh, "Active Issue Records").pack(side="left")
        self.issued_count = Badge(bh, "0 active", "info")
        self.issued_count.pack(side="right")

        self.issued = DataTable(
            bottom,
            [("issue_id", "Issue ID", 65), ("roll_number", "Roll No", 85), ("full_name", "Student", 150),
             ("title", "Book", 240), ("issue_date", "Issued", 90), ("due_date", "Due", 90),
             ("issued_by_name", "Issued By", 125), ("created_at", "Created At", 125),
             ("days_overdue", "Days Late", 70)],
            height=4,
            tag_rule=lambda r: "danger" if r["days_overdue"] else None,
        )
        self.issued.pack(fill="both", expand=True, padx=14, pady=(2, 12))

    def refresh(self, **_kwargs):
        self.student = self.book = None
        self.student_badge.set("None selected", "neutral")
        self.book_badge.set("None selected", "neutral")
        self._load_students(self.student_search.get())
        self._load_books(self.book_search.get())
        self._update_summary()
        with handle_errors(self):
            rows = IssueRepo.list_issued()
            self.issued.set_data(rows)
            self.issued_count.set(f"{len(rows)} active")

    def _load_students(self, term=""):
        with handle_errors(self):
            self.students.set_data(StudentRepo.list(term))

    def _load_books(self, term=""):
        with handle_errors(self):
            self.books.set_data(BookRepo.list(term))

    def _pick_student(self, row):
        if row:
            self.student = row
            self.student_badge.set(f"{row['roll_number']} ({row['borrowed']} out)", "primary")
            self._update_summary()

    def _pick_book(self, row):
        if row:
            self.book = row
            avail = int(row["available_quantity"])
            total = int(row["total_quantity"])
            self.book_badge.set(f"{avail} / {total} copies", "success" if avail > 0 else "danger")
            self._update_summary()

    def _update_summary(self):
        try:
            settings = SettingsRepo.get_all()
            loan_days = int(settings["loan_period_days"])
            max_books = settings["max_books_per_student"]
        except Exception:
            loan_days, max_books = 14, "?"

        today = date.today()
        due = today + timedelta(days=loan_days)
        staff_name = Session.user()["full_name"] if Session.is_authenticated() else "Staff"

        student = (f"{self.student['full_name']} ({self.student['roll_number']}) — "
                   f"{self.student['borrowed']}/{max_books} books out"
                   if self.student else "Select a student from Panel 1")
        if self.book:
            avail = int(self.book["available_quantity"])
            total = int(self.book["total_quantity"])
            issued = total - avail
            book = f"{self.book['title']} (ISBN {self.book['isbn']}) — {avail} available / {total} total ({issued} issued)"
        else:
            book = "Select a book from Panel 2"

        self.summary_label.configure(
            text=f"Student:  {student}     |     Book:  {book}\n"
                 f"Issue Date: {today:%Y-%m-%d}   •   Due Date: {due:%Y-%m-%d} ({loan_days} days)   •   "
                 f"Issued By: {staff_name}"
        )

    def _issue(self):
        if not self.student or not self.book:
            warn(self, "Please select both a student and a book.")
            return
        with handle_errors(self):
            result = IssueRepo.issue_book(self.student["student_id"], self.book["book_id"], Session.user_id())
            info(self, f"'{result['title']}' issued to {result['student']}.\n"
                       f"Issue ID: #{result['issue_id']}\n"
                       f"Issue date: {result['issue_date']}\nDue date: {result['due_date']}")
            self.refresh()


class ReturnPage(Page):
    title = "Return Books"
    subtitle = "Process book returns, inspect the returns ledger and audit issue history"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.record = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # ---- Top KPI strip ----
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.stat_issued = MiniStat(strip, "Currently Issued", 0, "primary")
        self.stat_overdue = MiniStat(strip, "Overdue Now", 0, "danger")
        self.stat_returns = MiniStat(strip, "Returns Recorded", 0, "success")
        for chip in (self.stat_issued, self.stat_overdue, self.stat_returns):
            chip.pack(side="left", padx=(0, 8))

        # ---- Search bar ----
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.search = SearchBar(top, "Search student, roll no, book title or ISBN...", self._load, width=400)
        self.search.pack(side="left")

        # ---- Tabs ----
        self.tabs = make_tabs(self)
        self.tabs.grid(row=2, column=0, sticky="nsew")
        issued_tab = self.tabs.add("Process Return (Issued)")
        returns_tab = self.tabs.add("Returns Ledger")
        history_tab = self.tabs.add("All Issue History")

        # Tab 1: Process Return
        issued_tab.grid_columnconfigure(0, weight=1)
        issued_tab.grid_rowconfigure(0, weight=1)
        self.issued = DataTable(
            issued_tab,
            [("issue_id", "Issue ID", 65), ("roll_number", "Roll No", 85), ("full_name", "Student", 145),
             ("title", "Book", 230), ("isbn", "ISBN", 110), ("issue_date", "Issued", 90),
             ("due_date", "Due", 90), ("issued_by_name", "Issued By", 120),
             ("days_overdue", "Days Late", 70), ("fine_due", "Fine Due", 80)],
            on_select=self._pick,
            tag_rule=lambda r: "danger" if r["days_overdue"] else None,
        )
        self.issued.grid(row=0, column=0, sticky="nsew", padx=4, pady=(4, 10))

        preview = ctk.CTkFrame(issued_tab, fg_color=COLORS["surface"], corner_radius=12,
                               border_width=1, border_color=COLORS["border"])
        preview.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 4))
        preview.grid_columnconfigure(0, weight=1)

        left_p = ctk.CTkFrame(preview, fg_color="transparent")
        left_p.grid(row=0, column=0, sticky="ew", padx=16, pady=12)
        self.preview_title = ctk.CTkLabel(left_p, text="Select an issued record above to preview return & fine",
                                          font=font(13, "bold"), text_color=COLORS["text"], anchor="w",
                                          justify="left")
        self.preview_title.pack(fill="x")
        self.info_label = ctk.CTkLabel(left_p, text="Return date, overdue days and processed-by staff are recorded automatically.",
                                       font=font(12), text_color=COLORS["muted"], anchor="w",
                                       justify="left")
        self.info_label.pack(fill="x", pady=(2, 0))
        bind_wrap(left_p, self.preview_title, self.info_label, pad=10, min_width=240)

        make_button(preview, "Confirm Return", self._return, "success", width=165, height=40).grid(
            row=0, column=1, padx=16)

        # Tab 2: Returns Ledger (`returns` entity)
        returns_tab.grid_columnconfigure(0, weight=1)
        returns_tab.grid_rowconfigure(0, weight=1)
        self.returns_table = DataTable(
            returns_tab,
            [("return_id", "Return ID", 70), ("issue_id", "Issue ID", 65), ("roll_number", "Roll No", 85),
             ("full_name", "Student", 140), ("title", "Book", 210), ("return_date", "Returned On", 95),
             ("days_overdue", "Overdue Days", 85), ("fine_amount", "Fine Amt", 80),
             ("fine_status", "Fine Status", 85), ("processed_by_name", "Processed By", 125),
             ("created_at", "Created At", 125)],
            tag_rule=lambda r: "warning" if r["fine_status"] == "Pending" else None,
        )
        self.returns_table.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        # Tab 3: All Issue History
        history_tab.grid_columnconfigure(0, weight=1)
        history_tab.grid_rowconfigure(0, weight=1)
        self.history = DataTable(
            history_tab,
            [("issue_id", "Issue ID", 65), ("return_id", "Return ID", 70), ("roll_number", "Roll No", 85),
             ("full_name", "Student", 140), ("title", "Book", 210), ("issue_date", "Issued", 90),
             ("due_date", "Due", 90), ("return_date", "Returned", 90), ("status", "Status", 75),
             ("issued_by_name", "Issued By", 115), ("processed_by_name", "Processed By", 115),
             ("days_overdue", "Days Late", 70), ("fine_amount", "Fine", 70)],
            tag_rule=lambda r: "danger" if r["status"] == "Issued" and r["days_overdue"] else None,
        )
        self.history.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

    def refresh(self, **_kwargs):
        self._load(self.search.get())

    def _load(self, term=""):
        self.record = None
        with handle_errors(self):
            issued_rows = IssueRepo.list_issued(term)
            returns_rows = IssueRepo.list_returns(term)
            history_rows = IssueRepo.list_history(term)
            self.issued.set_data(issued_rows)
            self.returns_table.set_data(returns_rows)
            self.history.set_data(history_rows)

            all_issued = IssueRepo.list_issued() if term else issued_rows
            all_returns = IssueRepo.list_returns() if term else returns_rows
            self.stat_issued.set(len(all_issued))
            self.stat_overdue.set(sum(1 for r in all_issued if r["days_overdue"] > 0))
            self.stat_returns.set(len(all_returns))

        self.preview_title.configure(text="Select an issued record above to preview return & fine")
        self.info_label.configure(
            text="Return date, overdue days and processed-by staff are recorded automatically.")

    def _pick(self, row):
        self.record = row
        if row:
            staff_name = Session.user()["full_name"] if Session.is_authenticated() else "Staff"
            self.preview_title.configure(
                text=f"Issue #{row['issue_id']}  •  {row['title']}  —  {row['full_name']} ({row['roll_number']})"
            )
            late = (f"{row['days_overdue']} day(s) overdue  •  Fine to generate: {money(row['fine_due'])}"
                    if row["days_overdue"] else "On time  •  No fine will be charged")
            self.info_label.configure(
                text=f"Return Date: {date.today():%Y-%m-%d}   |   {late}   |   Processed By: {staff_name}"
            )

    def _return(self):
        if not self.record:
            warn(self, "Please select an issued book first.")
            return
        row = self.record
        extra = (f"\n\nThis book is {row['days_overdue']} day(s) overdue.\nFine: {money(row['fine_due'])}"
                 if row["days_overdue"] else "")
        if not confirm(self, f"Return '{row['title']}' from {row['full_name']}?{extra}"):
            return
        with handle_errors(self):
            result = IssueRepo.return_book(row["issue_id"], Session.user_id())
            message = f"'{row['title']}' was returned on {result['return_date']}."
            if result["fine"] > 0:
                message += (f"\n\nOverdue by {result['days_overdue']} day(s). A fine of {money(result['fine'])} "
                            f"was recorded — collect it in Fine Management.")
            info(self, message)
            self._load(self.search.get())
