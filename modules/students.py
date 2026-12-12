"""Student management (`students` entity) and borrowing history dialog."""
import customtkinter as ctk

import validators as check
from config.settings import COLORS
from database import StudentRepo
from modules.widgets import (Badge, DataTable, Dialog, LabeledCombo, LabeledEntry, MiniStat, Page,
                             SearchBar, bind_wrap, confirm, font, handle_errors, info, make_button,
                             make_panel, panel_title, section_label, warn)

SEMESTERS = [str(n) for n in range(1, 11)]


class HistoryDialog(Dialog):
    def __init__(self, master, student):
        super().__init__(master, f"Borrowing History - {student['full_name']}", 960, 520)
        self.configure(fg_color=COLORS["page_bg"])

        header = make_panel(self)
        header.pack(fill="x", padx=16, pady=(16, 10))
        top = ctk.CTkFrame(header, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=12)

        left = ctk.CTkFrame(top, fg_color="transparent")
        left.pack(side="left")
        ctk.CTkLabel(left, text=student["full_name"], font=font(18, "bold"),
                     text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(
            left,
            text=f"Roll No: {student['roll_number']}  •  {student['department']} ({student['course']}, Sem {student['semester']})",
            font=font(12), text_color=COLORS["muted"], wraplength=640, justify="left"
        ).pack(anchor="w", pady=(2, 0))

        Badge(top, f"Books Currently Out: {student['borrowed']}",
              "warning" if student["borrowed"] else "success").pack(side="right")

        body = make_panel(self)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        table = DataTable(
            body,
            [("issue_id", "Issue ID", 65), ("title", "Book", 230), ("isbn", "ISBN", 110),
             ("issue_date", "Issued", 90), ("due_date", "Due", 90), ("return_date", "Returned", 90),
             ("status", "Status", 80), ("days_overdue", "Days Late", 70), ("fine_amount", "Fine", 70),
             ("fine_status", "Fine Status", 85)],
            height=12,
            tag_rule=lambda r: "danger" if r["status"] == "Issued" and r["days_overdue"] else None,
        )
        table.pack(fill="both", expand=True, padx=12, pady=12)
        with handle_errors(self):
            rows = StudentRepo.history(student["student_id"])
            table.set_data(rows)
            if not rows:
                ctk.CTkLabel(body, text="This student has not borrowed any books yet.",
                             font=font(12), text_color=COLORS["muted"]).pack(pady=(0, 10))

        make_button(self, "Close", self.destroy, "outline", width=95).pack(pady=(0, 14))


class StudentsPage(Page):
    title = "Students"
    subtitle = "Register students, manage academic profiles and inspect borrowing history"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.selected = None
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- Top KPI Strip ----
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.stat_total = MiniStat(strip, "Registered Students", 0, "primary")
        self.stat_active = MiniStat(strip, "Active Borrowers", 0, "warning")
        self.stat_books = MiniStat(strip, "Books Currently Out", 0, "info")
        for chip in (self.stat_total, self.stat_active, self.stat_books):
            chip.pack(side="left", padx=(0, 8))
        make_button(strip, "View Borrowing History", self._history, "outline", width=185, height=34).pack(
            side="right")

        # ---- Form (left) ----
        form = make_panel(self, width=320)
        form.grid(row=1, column=0, sticky="nsw", padx=(0, 14))
        form.grid_propagate(False)

        head = ctk.CTkFrame(form, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 4))
        panel_title(head, "Student Profile").pack(side="left")
        self.mode_badge = Badge(head, "New Student", "info")
        self.mode_badge.pack(side="right")

        body = ctk.CTkScrollableFrame(form, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8)

        section_label(body, "Academic Identity").pack(fill="x", padx=10, pady=(6, 2))
        self.roll = LabeledEntry(body, "Roll number *", "e.g. MCA2407")
        self.name = LabeledEntry(body, "Full name *", "Student full name")
        self.department = LabeledEntry(body, "Department *", "e.g. Computer Applications")
        self.course = LabeledEntry(body, "Course *", "e.g. MCA")
        self.semester = LabeledCombo(body, "Semester *", SEMESTERS)
        for widget in (self.roll, self.name, self.department, self.course, self.semester):
            widget.pack(fill="x", padx=10, pady=4)

        section_label(body, "Contact Information").pack(fill="x", padx=10, pady=(10, 2))
        self.phone = LabeledEntry(body, "Phone number *", "10-digit mobile")
        self.email = LabeledEntry(body, "Email *", "name@example.com")
        self.phone.pack(fill="x", padx=10, pady=4)
        self.email.pack(fill="x", padx=10, pady=4)

        self.reg_label = ctk.CTkLabel(body, text="Registration date is set automatically.",
                                      font=font(11), text_color=COLORS["muted"], anchor="w",
                                      justify="left")
        self.reg_label.pack(fill="x", padx=12, pady=(6, 4))
        bind_wrap(body, self.reg_label, pad=28, min_width=200)

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=14)
        buttons.grid_columnconfigure((0, 1), weight=1)
        make_button(buttons, "Register", self._add, "success").grid(row=0, column=0, padx=3, pady=3, sticky="ew")
        make_button(buttons, "Update", self._update, "primary").grid(row=0, column=1, padx=3, pady=3, sticky="ew")
        make_button(buttons, "Delete", self._delete, "danger").grid(row=1, column=0, padx=3, pady=3, sticky="ew")
        make_button(buttons, "Clear", self._clear, "outline").grid(row=1, column=1, padx=3, pady=3, sticky="ew")

        # ---- Table (right) ----
        right = make_panel(self)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(right, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=14)
        self.search = SearchBar(top, "Search name, roll no, dept, course...",
                                self._load_table, width=250)
        self.search.pack(side="left")
        self.count_label = ctk.CTkLabel(top, text="0 student(s)",
                                        font=font(12), text_color=COLORS["muted"])
        self.count_label.pack(side="right")

        self.table = DataTable(
            right,
            [("student_id", "ID", 45), ("roll_number", "Roll No", 90), ("full_name", "Name", 155),
             ("department", "Department", 145), ("course", "Course", 95), ("semester", "Sem", 45),
             ("phone", "Phone", 100), ("email", "Email", 180), ("registration_date", "Registered", 90),
             ("borrowed", "Books Out", 75)],
            on_select=self._on_select,
            on_double_click=lambda _r: self._history(),
            tag_rule=lambda r: "warning" if r["borrowed"] else None,
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 6))
        ctk.CTkLabel(right, text="Tip: Double-click any student row to view full borrowing history.",
                     font=font(11), text_color=COLORS["muted"], anchor="w").grid(
            row=2, column=0, sticky="w", padx=16, pady=(0, 10))

    def refresh(self, **_kwargs):
        self._load_table(self.search.get())

    def _load_table(self, term=""):
        with handle_errors(self):
            rows = StudentRepo.list(term)
            self.table.set_data(rows)
            self.count_label.configure(text=f"{len(rows)} student(s)")
            all_rows = StudentRepo.list() if term else rows
            self.stat_total.set(len(all_rows))
            self.stat_active.set(sum(1 for r in all_rows if r["borrowed"] > 0))
            self.stat_books.set(sum(int(r["borrowed"]) for r in all_rows))

    def _on_select(self, row):
        if not row:
            return
        self.selected = row
        self.mode_badge.set(f"ID #{row['student_id']}", "primary")
        self.name.set(row["full_name"])
        self.roll.set(row["roll_number"])
        self.department.set(row["department"])
        self.course.set(row["course"])
        self.semester.set(row["semester"])
        self.phone.set(row["phone"])
        self.email.set(row["email"])
        self.reg_label.configure(
            text=f"Registered on {row['registration_date']}  •  Currently holding {row['borrowed']} book(s)")

    def _clear(self):
        self.selected = None
        self.mode_badge.set("New Student", "info")
        for field in (self.name, self.roll, self.department, self.course, self.phone, self.email):
            field.clear()
        self.semester.set("1")
        self.reg_label.configure(text="Registration date is set automatically.")
        self.table.clear_selection()

    def _collect(self) -> dict:
        return {
            "full_name": check.required(self.name.get(), "Full name", 100),
            "roll_number": check.roll_number(self.roll.get()),
            "department": check.required(self.department.get(), "Department", 100),
            "course": check.required(self.course.get(), "Course", 100),
            "semester": check.integer(self.semester.get(), "Semester", 1, 12),
            "phone": check.phone(self.phone.get()),
            "email": check.email(self.email.get()),
        }

    def _add(self):
        with handle_errors(self):
            data = self._collect()
            StudentRepo.add(data)
            info(self, f"Student '{data['full_name']}' registered.")
            self._clear()
            self._load_table(self.search.get())

    def _update(self):
        with handle_errors(self):
            if not self.selected:
                warn(self, "Select a student in the table first.")
                return
            data = self._collect()
            StudentRepo.update(self.selected["student_id"], data)
            info(self, "Student details updated.")
            self._clear()
            self._load_table(self.search.get())

    def _delete(self):
        with handle_errors(self):
            if not self.selected:
                warn(self, "Select a student in the table first.")
                return
            if confirm(self, f"Delete student '{self.selected['full_name']}'?"):
                StudentRepo.delete(self.selected["student_id"])
                info(self, "Student deleted.")
                self._clear()
                self._load_table(self.search.get())

    def _history(self):
        if not self.selected:
            warn(self, "Select a student in the table first.")
            return
        HistoryDialog(self, self.selected)
