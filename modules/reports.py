"""Reports page: run any report on screen and export it to CSV or PDF."""
from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk

from config.settings import COLORS, EXPORT_DIR
from database import Database, ReportRepo
from exporters import export_csv, export_pdf
from exceptions import AppError
from modules.widgets import (Badge, DataTable, LabeledCombo, Page, error, font, handle_errors, info,
                             make_button, make_panel, warn)
from utils import format_cell, money


class ReportsPage(Page):
    title = "Reports"
    subtitle = "Generate analytical reports across all entities and export to CSV or PDF"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.columns, self.rows, self.students = [], [], {}
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        controls = make_panel(self)
        controls.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        inner = ctk.CTkFrame(controls, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)

        self.names = list(ReportRepo.REPORTS.values())
        self.report = LabeledCombo(inner, "Report Type", self.names)
        self.report.combo.configure(width=235, command=lambda _v: self._toggle_student())
        self.report.pack(side="left")

        self.student = LabeledCombo(inner, "Student", [""])
        self.student.combo.configure(width=215)

        make_button(inner, "Generate Report", self._generate, "primary", width=130).pack(
            side="right", anchor="s")
        make_button(inner, "Export PDF", lambda: self._export("pdf"), "danger", width=100).pack(
            side="right", anchor="s", padx=6)
        make_button(inner, "Export CSV", lambda: self._export("csv"), "success", width=100).pack(
            side="right", anchor="s")

        panel = make_panel(self)
        panel.grid(row=1, column=0, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(panel, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 4))
        self.report_heading = ctk.CTkLabel(head, text="Select a report and click Generate Report",
                                           font=font(15, "bold"), text_color=COLORS["text"])
        self.report_heading.pack(side="left")
        self.footer_badge = Badge(head, "0 records", "neutral")
        self.footer_badge.pack(side="right")

        self.table = DataTable(panel, [("c", "Report Preview", 400)])
        self.table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(4, 8))

        self.footer = ctk.CTkLabel(panel, text="", font=font(12), text_color=COLORS["muted"], anchor="w")
        self.footer.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 12))

    def refresh(self, **_kwargs):
        with handle_errors(self):
            rows = Database.fetch_all("SELECT student_id, roll_number, full_name FROM students "
                                      "ORDER BY full_name")
            self.students = {f"{r['roll_number']} - {r['full_name']}": r["student_id"] for r in rows}
            self.student.set_values(list(self.students))
            if self.student.get() not in self.students and self.students:
                self.student.set(next(iter(self.students)))
        self._toggle_student()

    def _current_key(self):
        label = self.report.get()
        return next((k for k, v in ReportRepo.REPORTS.items() if v == label), "all_books")

    def _toggle_student(self):
        if self._current_key() == "student_history":
            self.student.pack(side="left", padx=(10, 0))
        else:
            self.student.pack_forget()

    def _generate(self):
        with handle_errors(self):
            key = self._current_key()
            student_id = self.students.get(self.student.get()) if key == "student_history" else None
            self.columns, self.rows = ReportRepo.run(key, student_id)
            specs = []
            for index, name in enumerate(self.columns):
                longest = max([len(name)] + [len(format_cell(r[index])) for r in self.rows[:100]])
                specs.append((f"c{index}", name, max(70, min(260, longest * 8 + 24))))
            self.table.set_columns(specs)
            self.table.set_data([{f"c{i}": v for i, v in enumerate(row)} for row in self.rows])

            self.report_heading.configure(text=self.report.get())
            self.footer_badge.set(f"{len(self.rows)} record(s)", "primary" if self.rows else "neutral")
            text = f"Generated {datetime.now():%Y-%m-%d %H:%M}  •  {len(self.rows)} record(s)"
            if key == "fine_collection" and self.rows:
                paid = sum(float(r[5]) for r in self.rows if r[6] == "Paid")
                pending = sum(float(r[5]) for r in self.rows if r[6] == "Pending")
                text += f"   |   Collected: {money(paid)}   |   Pending: {money(pending)}"
            self.footer.configure(text=text)

    def _export(self, kind):
        if not self.columns:
            warn(self, "Generate a report first, then export it.")
            return
        label = self.report.get()
        EXPORT_DIR.mkdir(exist_ok=True)
        default = f"{self._current_key()}_{datetime.now():%Y%m%d_%H%M}.{kind}"
        path = filedialog.asksaveasfilename(
            parent=self, initialdir=str(EXPORT_DIR), initialfile=default, defaultextension=f".{kind}",
            filetypes=[("CSV file", "*.csv")] if kind == "csv" else [("PDF file", "*.pdf")])
        if not path:
            return
        try:
            count = (export_csv(path, self.columns, self.rows) if kind == "csv"
                     else export_pdf(path, label, self.columns, self.rows))
            info(self, f"Exported {count} record(s) to:\n{path}")
        except (OSError, AppError) as exc:
            error(self, f"Could not export the report:\n{exc}")
