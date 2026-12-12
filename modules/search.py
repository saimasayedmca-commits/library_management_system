"""Global search across books, students, ISBN numbers and issued records."""
import customtkinter as ctk

from config.settings import COLORS
from database import BookRepo, IssueRepo, StudentRepo
from modules.widgets import Badge, DataTable, Page, SearchBar, font, handle_errors, make_tabs


class SearchPage(Page):
    title = "Search Results"
    subtitle = "Unified lookup across Books, Students and Active Issue Records"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.search = SearchBar(top, "Type to search everything...", self._run, width=440)
        self.search.pack(side="left")

        summary_row = ctk.CTkFrame(self, fg_color="transparent")
        summary_row.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.summary = ctk.CTkLabel(summary_row, text="Type something to search.", font=font(13),
                                    text_color=COLORS["muted"], anchor="w")
        self.summary.pack(side="left")
        self.b_badge = Badge(summary_row, "0 Books", "info")
        self.s_badge = Badge(summary_row, "0 Students", "success")
        self.i_badge = Badge(summary_row, "0 Issued", "warning")
        for b in (self.i_badge, self.s_badge, self.b_badge):
            b.pack(side="right", padx=(6, 0))

        tabs = make_tabs(self)
        tabs.grid(row=2, column=0, sticky="nsew")
        tab_books, tab_students, tab_issued = tabs.add("Books"), tabs.add("Students"), tabs.add("Issued Books")
        for tab in (tab_books, tab_students, tab_issued):
            tab.grid_columnconfigure(0, weight=1)
            tab.grid_rowconfigure(0, weight=1)

        self.books = DataTable(tab_books, [
            ("book_id", "ID", 50), ("isbn", "ISBN", 120), ("title", "Title", 250), ("author", "Author", 160),
            ("category_name", "Category", 110), ("total_quantity", "Total", 60), ("available_quantity", "Available", 75)],
            tag_rule=lambda r: "danger" if r["available_quantity"] == 0 else None)
        self.students = DataTable(tab_students, [
            ("student_id", "ID", 50), ("roll_number", "Roll No", 100), ("full_name", "Name", 170),
            ("department", "Department", 140), ("course", "Course", 100),
            ("phone", "Phone", 110), ("email", "Email", 190), ("borrowed", "Books Out", 75)])
        self.issued = DataTable(tab_issued, [
            ("issue_id", "Issue ID", 70), ("roll_number", "Roll No", 95), ("full_name", "Student", 155),
            ("title", "Book", 240), ("isbn", "ISBN", 110), ("due_date", "Due", 90),
            ("issued_by_name", "Issued By", 120), ("days_overdue", "Days Late", 75)],
            tag_rule=lambda r: "danger" if r["days_overdue"] else None)
        for table in (self.books, self.students, self.issued):
            table.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

    def refresh(self, query=None, **_kwargs):
        if query is not None:
            self.search.set(query)
        self._run(self.search.get())

    def _run(self, term):
        if not term:
            for table in (self.books, self.students, self.issued):
                table.set_data([])
            self.summary.configure(text="Type something to search.")
            self.b_badge.set("0 Books")
            self.s_badge.set("0 Students")
            self.i_badge.set("0 Issued")
            return
        with handle_errors(self):
            books, students, issued = BookRepo.list(term), StudentRepo.list(term), IssueRepo.list_issued(term)
            self.books.set_data(books)
            self.students.set_data(students)
            self.issued.set_data(issued)
            self.summary.configure(text=f"Search results for '{term}'")
            self.b_badge.set(f"{len(books)} Books")
            self.s_badge.set(f"{len(students)} Students")
            self.i_badge.set(f"{len(issued)} Issued")
