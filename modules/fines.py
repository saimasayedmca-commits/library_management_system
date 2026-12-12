"""Fine management (`fines` entity): pending fines, payments, history and accruing overdue fines."""
import customtkinter as ctk

from config.settings import COLORS
from database import FineRepo, IssueRepo
from modules.widgets import (DataTable, LabeledCombo, Page, SearchBar, StatCard, bind_wrap, confirm,
                             font, handle_errors, info, make_button, make_tabs, warn)
from security import Session
from utils import money

PAYMENT_METHODS = ["Cash", "UPI", "Card", "Online"]


class FinesPage(Page):
    title = "Fine Management"
    subtitle = "Settle pending fines, audit payment receipts and monitor accruing overdue charges"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.fine = None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # ---- 3 KPI Cards ----
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=0, column=0, sticky="ew")
        cards.grid_columnconfigure((0, 1, 2), weight=1, uniform="c")
        self.card_pending = StatCard(cards, "Pending Fines", "PD", COLORS["warning"],
                                     soft_bg=COLORS["warning_soft"])
        self.card_collected = StatCard(cards, "Fines Collected", "CL", COLORS["success"],
                                       soft_bg=COLORS["success_soft"])
        self.card_accruing = StatCard(cards, "Accruing on Overdue Books", "AC", COLORS["danger"],
                                      soft_bg=COLORS["danger_soft"])
        for col, card in enumerate((self.card_pending, self.card_collected, self.card_accruing)):
            card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 6, 0 if col == 2 else 6))

        # ---- Search bar ----
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=1, column=0, sticky="ew", pady=12)
        self.search = SearchBar(top, "Search student, roll no or book...", self._load, width=360)
        self.search.pack(side="left")

        # ---- Tabs ----
        tabs = make_tabs(self)
        tabs.grid(row=2, column=0, sticky="nsew")
        pending_tab = tabs.add("Pending Fines")
        history_tab = tabs.add("Payment History")
        overdue_tab = tabs.add("Overdue (Accruing)")
        for tab in (pending_tab, history_tab, overdue_tab):
            tab.grid_columnconfigure(0, weight=1)
            tab.grid_rowconfigure(0, weight=1)

        # Tab 1: Pending Fines
        self.pending = DataTable(
            pending_tab,
            [("fine_id", "Fine ID", 60), ("return_id", "Return ID", 70), ("roll_number", "Roll No", 90),
             ("full_name", "Student", 150), ("title", "Book", 230), ("return_date", "Returned", 90),
             ("days_overdue", "Days Late", 75), ("amount", "Amount", 85)],
            on_select=self._pick_fine,
            tag_rule=lambda _r: "warning",
        )
        self.pending.grid(row=0, column=0, sticky="nsew", padx=4, pady=(4, 10))

        pay_bar = ctk.CTkFrame(pending_tab, fg_color=COLORS["surface"], corner_radius=12,
                               border_width=1, border_color=COLORS["border"])
        pay_bar.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 4))
        pay_bar.grid_columnconfigure(0, weight=1)

        summary_box = ctk.CTkFrame(pay_bar, fg_color="transparent")
        summary_box.grid(row=0, column=0, sticky="ew", padx=16, pady=10)
        self.fine_title = ctk.CTkLabel(summary_box, text="Select a pending fine above to record payment",
                                       font=font(13, "bold"), text_color=COLORS["text"], anchor="w",
                                       justify="left")
        self.fine_title.pack(fill="x")
        self.fine_meta = ctk.CTkLabel(summary_box, text="Collector and payment timestamp are saved automatically.",
                                      font=font(12), text_color=COLORS["muted"], anchor="w",
                                      justify="left")
        self.fine_meta.pack(fill="x", pady=(2, 0))
        bind_wrap(summary_box, self.fine_title, self.fine_meta, pad=10, min_width=220)

        controls = ctk.CTkFrame(pay_bar, fg_color="transparent")
        controls.grid(row=0, column=1, padx=16, pady=10)
        self.method = LabeledCombo(controls, "Payment method", PAYMENT_METHODS)
        self.method.combo.configure(width=130)
        self.method.pack(side="left", padx=(0, 12))
        make_button(controls, "Record Payment", self._pay, "success", width=165, height=40).pack(
            side="left", anchor="s")

        # Tab 2: Payment History
        self.paid = DataTable(
            history_tab,
            [("fine_id", "Fine ID", 60), ("return_id", "Return ID", 70), ("roll_number", "Roll No", 90),
             ("full_name", "Student", 145), ("title", "Book", 210), ("days_overdue", "Days Late", 70),
             ("amount", "Amount", 80), ("payment_date", "Paid On", 125),
             ("payment_method", "Method", 80), ("collected_by_name", "Collected By", 130)],
            tag_rule=lambda _r: "success",
        )
        self.paid.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        # Tab 3: Overdue (Accruing)
        self.overdue = DataTable(
            overdue_tab,
            [("issue_id", "Issue ID", 70), ("roll_number", "Roll No", 90), ("full_name", "Student", 150),
             ("title", "Book", 260), ("due_date", "Due", 90), ("days_overdue", "Days Late", 80),
             ("fine_due", "Fine So Far", 95)],
            tag_rule=lambda _r: "danger",
        )
        self.overdue.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        ctk.CTkLabel(
            overdue_tab,
            text="These books have not been returned yet. A payable fine row is generated when the book is returned.",
            font=font(12), text_color=COLORS["muted"], wraplength=780, justify="left"
        ).grid(row=1, column=0, sticky="w", padx=6, pady=(6, 4))

    def refresh(self, **_kwargs):
        self._load(self.search.get())

    def _load(self, term=""):
        self.fine = None
        self.fine_title.configure(text="Select a pending fine above to record payment")
        self.fine_meta.configure(text="Collector and payment timestamp are saved automatically.")
        with handle_errors(self):
            summary = FineRepo.summary()
            self.card_pending.set(money(summary["pending"]), "awaiting settlement")
            self.card_collected.set(money(summary["collected"]), "total collected")
            self.card_accruing.set(money(summary["accruing"]), "if returned today")
            self.pending.set_data(FineRepo.by_status("Pending", term))
            self.paid.set_data(FineRepo.by_status("Paid", term))
            self.overdue.set_data(IssueRepo.list_issued(term, overdue_only=True))

    def _pick_fine(self, row):
        self.fine = row
        if row:
            staff_name = Session.user()["full_name"] if Session.is_authenticated() else "Staff"
            self.fine_title.configure(
                text=f"Fine #{row['fine_id']} (Return #{row['return_id']})  •  {row['full_name']} ({row['roll_number']})"
            )
            self.fine_meta.configure(
                text=f"Book: {row['title']}   |   Amount Due: {money(row['amount'])}   |   Collector: {staff_name}"
            )

    def _pay(self):
        if not self.fine:
            warn(self, "Select a pending fine first.")
            return
        row, method = self.fine, self.method.get()
        if not confirm(self, f"Record payment of {money(row['amount'])} from {row['full_name']} ({method})?"):
            return
        with handle_errors(self):
            FineRepo.record_payment(row["fine_id"], method, Session.user_id())
            info(self, f"Payment of {money(row['amount'])} recorded.")
            self._load(self.search.get())
