"""Settings: theme, library rules (fine per day, loan period, borrow limit), password & ER schema info."""
import customtkinter as ctk

import validators as check
from config.settings import APP_NAME, APP_VERSION, COLORS, DB_CONFIG
from database import SettingsRepo, UserRepo
from modules.widgets import (Badge, LabeledEntry, Page, apply_tree_style, font, handle_errors, info,
                             make_button, make_panel, panel_title)
from security import Session


class SettingsPage(Page):
    title = "Settings"
    subtitle = "Appearance, circulation rules, account security and ER model reference"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure((0, 1), weight=1, uniform="s")

        # Appearance
        look = make_panel(scroll)
        look.grid(row=0, column=0, sticky="nsew", padx=(0, 7), pady=(0, 14))
        panel_title(look, "Appearance & Theme").pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(look, text="Switch between Light, Dark or System appearance mode.",
                     font=font(12), text_color=COLORS["muted"]).pack(anchor="w", padx=18, pady=(0, 12))
        self.theme = ctk.CTkSegmentedButton(
            look, values=["Light", "Dark", "System"], command=self._set_theme, font=font(13, "bold"),
            selected_color=COLORS["primary"], selected_hover_color=COLORS["primary_hover"]
        )
        self.theme.pack(anchor="w", padx=18, pady=(0, 18))

        # Library Rules
        rules = make_panel(scroll)
        rules.grid(row=0, column=1, sticky="nsew", padx=(7, 0), pady=(0, 14))
        panel_title(rules, "Circulation & Fine Rules").pack(anchor="w", padx=18, pady=(16, 6))
        self.fine = LabeledEntry(rules, "Fine per overdue day")
        self.loan = LabeledEntry(rules, "Loan period (days)")
        self.max_books = LabeledEntry(rules, "Maximum books per student")
        for widget in (self.fine, self.loan, self.max_books):
            widget.pack(fill="x", padx=18, pady=5)
        make_button(rules, "Save Rules", self._save_rules, "success", width=135).pack(
            anchor="w", padx=18, pady=14)

        # Password
        security = make_panel(scroll)
        security.grid(row=1, column=0, sticky="nsew", padx=(0, 7))
        panel_title(security, "Change Password").pack(anchor="w", padx=18, pady=(16, 6))
        self.current = LabeledEntry(security, "Current password", show="\u2022")
        self.new = LabeledEntry(security, "New password (min 8 chars, letters + digits)", show="\u2022")
        self.repeat = LabeledEntry(security, "Confirm new password", show="\u2022")
        for widget in (self.current, self.new, self.repeat):
            widget.pack(fill="x", padx=18, pady=5)
        make_button(security, "Update Password", self._change_password, "primary", width=165).pack(
            anchor="w", padx=18, pady=14)

        # System & ER Entities Info
        about = make_panel(scroll)
        about.grid(row=1, column=1, sticky="nsew", padx=(7, 0))
        ahead = ctk.CTkFrame(about, fg_color="transparent")
        ahead.pack(fill="x", padx=18, pady=(16, 6))
        panel_title(ahead, "System & ER Schema").pack(side="left")
        Badge(ahead, f"v{APP_VERSION}", "primary").pack(side="right")

        self.about_label = ctk.CTkLabel(about, text="", font=font(13), justify="left", anchor="w",
                                        text_color=COLORS["text"])
        self.about_label.pack(anchor="w", padx=18, pady=(0, 10))

        entities_box = ctk.CTkFrame(about, fg_color=COLORS["surface"], corner_radius=10,
                                    border_width=1, border_color=COLORS["border"])
        entities_box.pack(fill="x", padx=18, pady=(0, 18))
        ctk.CTkLabel(entities_box, text="Active ER Entities (MySQL)", font=font(12, "bold"),
                     text_color=COLORS["text"], anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(
            entities_box,
            text="1. users (1:M Issue, Returns, Fines)\n"
                 "2. categories (1:M Books)\n"
                 "3. books (M:1 Category, 1:M Issue)\n"
                 "4. students (1:M Issue)\n"
                 "5. issue_records (1:1 Returns)\n"
                 "6. returns (1:M Fines)\n"
                 "7. fines (linked to Returns & Users)",
            font=font(12), text_color=COLORS["muted"], justify="left", anchor="w"
        ).pack(fill="x", padx=12, pady=(0, 10))

    def refresh(self, **_kwargs):
        with handle_errors(self):
            values = SettingsRepo.get_all()
            self.theme.set(values["theme"])
            self.fine.set(values["fine_per_day"])
            self.loan.set(values["loan_period_days"])
            self.max_books.set(values["max_books_per_student"])
        user = Session.user()
        self.about_label.configure(
            text=f"{APP_NAME}\nSigned in: {user['full_name']} (@{user['username']}, {user['role']})\n"
                 f"Database: {DB_CONFIG['database']} @ {DB_CONFIG['host']}:{DB_CONFIG['port']}")

    def _set_theme(self, mode):
        with handle_errors(self):
            SettingsRepo.set_many({"theme": mode})
            ctk.set_appearance_mode(mode)
            apply_tree_style()

    def _save_rules(self):
        with handle_errors(self):
            fine = check.decimal_number(self.fine.get(), "Fine per day", 0, 10000)
            loan = check.integer(self.loan.get(), "Loan period", 1, 365)
            maximum = check.integer(self.max_books.get(), "Maximum books", 1, 50)
            SettingsRepo.set_many({"fine_per_day": f"{fine:.2f}", "loan_period_days": loan,
                                   "max_books_per_student": maximum})
            info(self, "Library rules saved. They apply to new issues and returns.")

    def _change_password(self):
        with handle_errors(self):
            new = check.password_strength(self.new.entry.get())
            if new != self.repeat.entry.get():
                raise check.ValidationError("The new passwords do not match.")
            UserRepo.change_password(Session.user_id(), self.current.entry.get(), new)
            for field in (self.current, self.new, self.repeat):
                field.clear()
            info(self, "Password updated successfully.")
