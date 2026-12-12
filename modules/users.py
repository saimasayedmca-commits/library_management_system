"""Staff & user management (`users` entity: Admin and Librarian accounts)."""
import customtkinter as ctk

import validators as check
from config.settings import COLORS
from database import UserRepo
from modules.widgets import (Badge, DataTable, Dialog, LabeledCombo, LabeledEntry, MiniStat, Page,
                             SearchBar, bind_wrap, confirm, font, handle_errors, info, make_button,
                             make_panel, panel_title, section_label, warn)
from security import Session

ROLES = ["Admin", "Librarian"]


class ResetPasswordDialog(Dialog):
    """Modal for Admin to reset a staff member's password."""

    def __init__(self, master, user_row):
        super().__init__(master, f"Reset Password - {user_row['username']}", 430, 330)
        self.user_row = user_row
        self.configure(fg_color=COLORS["page_bg"])
        panel = make_panel(self)
        panel.pack(fill="both", expand=True, padx=16, pady=16)

        title_lbl = panel_title(panel, f"Reset password for {user_row['full_name']}")
        title_lbl.configure(wraplength=360, justify="left")
        title_lbl.pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(panel, text=f"Username: {user_row['username']}  •  Role: {user_row['role']}",
                     font=font(12), text_color=COLORS["muted"]).pack(anchor="w", padx=18, pady=(0, 12))

        self.pw = LabeledEntry(panel, "New password * (min 8 chars, letters + digits)", show="\u2022")
        self.pw.pack(fill="x", padx=18, pady=4)
        self.confirm_pw = LabeledEntry(panel, "Confirm password *", show="\u2022")
        self.confirm_pw.pack(fill="x", padx=18, pady=4)

        row = ctk.CTkFrame(panel, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(14, 16))
        make_button(row, "Save Password", self._save, "primary", width=140).pack(side="right")
        make_button(row, "Cancel", self.destroy, "outline", width=90).pack(side="right", padx=(0, 8))

    def _save(self):
        with handle_errors(self):
            Session.require_admin()
            pw = check.password_strength(self.pw.entry.get())
            if pw != self.confirm_pw.entry.get():
                raise check.ValidationError("Passwords do not match.")
            UserRepo.reset_password(self.user_row["user_id"], pw)
            info(self, f"Password updated for '{self.user_row['username']}'.")
            self.destroy()


class UsersPage(Page):
    title = "Users & Staff"
    subtitle = "Manage Admin and Librarian accounts and view their transaction activity"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.selected = None
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- Top KPI strip ----
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.stat_total = MiniStat(strip, "Total Staff", 0, "primary")
        self.stat_admins = MiniStat(strip, "Admins", 0, "success")
        self.stat_librarians = MiniStat(strip, "Librarians", 0, "info")
        for chip in (self.stat_total, self.stat_admins, self.stat_librarians):
            chip.pack(side="left", padx=(0, 10))
        self.access_badge = Badge(strip, "ADMIN ACCESS", "primary")
        self.access_badge.pack(side="right")

        # ---- Left form ----
        form = make_panel(self, width=320)
        form.grid(row=1, column=0, sticky="nsw", padx=(0, 14))
        form.grid_propagate(False)

        head = ctk.CTkFrame(form, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 4))
        panel_title(head, "Staff Account").pack(side="left")
        self.mode_badge = Badge(head, "New User", "info")
        self.mode_badge.pack(side="right")

        body = ctk.CTkScrollableFrame(form, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8)

        section_label(body, "Identity & Role").pack(fill="x", padx=10, pady=(8, 4))
        self.full_name = LabeledEntry(body, "Full name *", "e.g. Meera Krishnan")
        self.username = LabeledEntry(body, "Username *", "e.g. meera.lib")
        self.role = LabeledCombo(body, "Role *", ROLES)
        self.password = LabeledEntry(body, "Initial password * (new user only)",
                                     "Min 8 chars, letters + digits", show="\u2022")
        for w in (self.full_name, self.username, self.role, self.password):
            w.pack(fill="x", padx=10, pady=5)

        self.meta_label = ctk.CTkLabel(
            body, text="Created timestamp is set automatically.",
            font=font(12), text_color=COLORS["muted"], anchor="w", justify="left"
        )
        self.meta_label.pack(fill="x", padx=12, pady=(8, 4))
        bind_wrap(body, self.meta_label, pad=28, min_width=200)

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=14)
        buttons.grid_columnconfigure((0, 1), weight=1)
        self.btn_add = make_button(buttons, "Create User", self._add, "success")
        self.btn_update = make_button(buttons, "Update", self._update, "primary")
        self.btn_delete = make_button(buttons, "Delete", self._delete, "danger")
        self.btn_clear = make_button(buttons, "Clear", self._clear, "outline")
        self.btn_reset = make_button(buttons, "Reset Password", self._reset_pw, "secondary")

        self.btn_add.grid(row=0, column=0, padx=3, pady=3, sticky="ew")
        self.btn_update.grid(row=0, column=1, padx=3, pady=3, sticky="ew")
        self.btn_delete.grid(row=1, column=0, padx=3, pady=3, sticky="ew")
        self.btn_clear.grid(row=1, column=1, padx=3, pady=3, sticky="ew")
        self.btn_reset.grid(row=2, column=0, columnspan=2, padx=3, pady=(6, 0), sticky="ew")

        # ---- Right table ----
        right = make_panel(self)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(right, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=14)
        self.search = SearchBar(top, "Search name, username or role...", self._load_table, width=240)
        self.search.pack(side="left")
        self.count_label = ctk.CTkLabel(top, text="", font=font(12), text_color=COLORS["muted"])
        self.count_label.pack(side="right")

        self.table = DataTable(
            right,
            [("user_id", "ID", 50), ("username", "Username", 120), ("full_name", "Full Name", 180),
             ("role", "Role", 90), ("issued_count", "Issued", 70), ("returns_count", "Returns", 75),
             ("fines_count", "Fines Coll.", 85), ("created_at", "Created At", 140)],
            on_select=self._on_select,
            tag_rule=lambda r: "success" if r["role"] == "Admin" else None,
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

    def _is_admin(self) -> bool:
        return Session.is_admin()

    def refresh(self, **_kwargs):
        admin = self._is_admin()
        self.access_badge.set("ADMIN ACCESS" if admin else "READ-ONLY (LIBRARIAN)",
                              "primary" if admin else "warning")
        state = "normal" if admin else "disabled"
        for btn in (self.btn_add, self.btn_update, self.btn_delete, self.btn_reset):
            btn.configure(state=state)
        self._load_table(self.search.get())

    def _load_table(self, term=""):
        with handle_errors(self):
            rows = UserRepo.list(term)
            self.table.set_data(rows)
            self.count_label.configure(text=f"{len(rows)} staff account(s)")
            all_rows = UserRepo.list() if term else rows
            self.stat_total.set(len(all_rows))
            self.stat_admins.set(sum(1 for r in all_rows if r["role"] == "Admin"))
            self.stat_librarians.set(sum(1 for r in all_rows if r["role"] == "Librarian"))

    def _on_select(self, row):
        if not row:
            return
        self.selected = row
        self.mode_badge.set(f"ID #{row['user_id']}", "primary")
        self.full_name.set(row["full_name"])
        self.username.set(row["username"])
        self.role.set(row["role"])
        self.password.clear()
        self.password.set_state("disabled")
        self.meta_label.configure(
            text=f"Created: {row['created_at']}\n"
                 f"Activity: {row['issued_count']} issued • {row['returns_count']} returns • {row['fines_count']} fines"
        )

    def _clear(self):
        self.selected = None
        self.mode_badge.set("New User", "info")
        for field in (self.full_name, self.username, self.password):
            field.clear()
        self.password.set_state("normal")
        self.role.set("Librarian")
        self.meta_label.configure(text="Created timestamp is set automatically.")
        self.table.clear_selection()

    def _add(self):
        with handle_errors(self):
            Session.require_admin()
            data = {
                "full_name": check.required(self.full_name.get(), "Full name", 100),
                "username": check.username(self.username.get()),
                "role": self.role.get() if self.role.get() in ROLES else "Librarian",
                "password": check.password_strength(self.password.entry.get()),
            }
            UserRepo.add(data)
            info(self, f"Staff account '{data['username']}' ({data['role']}) created.")
            self._clear()
            self._load_table(self.search.get())

    def _update(self):
        with handle_errors(self):
            Session.require_admin()
            if not self.selected:
                warn(self, "Select a user in the table first.")
                return
            data = {
                "full_name": check.required(self.full_name.get(), "Full name", 100),
                "username": check.username(self.username.get()),
                "role": self.role.get() if self.role.get() in ROLES else "Librarian",
            }
            UserRepo.update(self.selected["user_id"], data)
            info(self, f"User '{data['username']}' updated.")
            self._clear()
            self._load_table(self.search.get())

    def _reset_pw(self):
        with handle_errors(self):
            Session.require_admin()
            if not self.selected:
                warn(self, "Select a user in the table first.")
                return
            ResetPasswordDialog(self, self.selected)

    def _delete(self):
        with handle_errors(self):
            Session.require_admin()
            if not self.selected:
                warn(self, "Select a user in the table first.")
                return
            if confirm(self, f"Delete staff account '{self.selected['username']}'?"):
                UserRepo.delete(self.selected["user_id"], Session.user_id())
                info(self, "User account deleted.")
                self._clear()
                self._load_table(self.search.get())
