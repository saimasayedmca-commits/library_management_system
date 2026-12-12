"""Staff login screen (username + hashed-password authentication)."""
import time

import customtkinter as ctk

from config.settings import APP_NAME, APP_VERSION, COLORS
from database import UserRepo
from exceptions import AppError
from modules.widgets import Badge, LabeledEntry, font, make_button
from security import Session

MAX_ATTEMPTS = 5
LOCK_SECONDS = 30


class LoginFrame(ctk.CTkFrame):
    def __init__(self, master, on_success):
        super().__init__(master, fg_color=COLORS["page_bg"])
        self._on_success = on_success
        self._failures = 0
        self._locked_until = 0.0

        shell = ctk.CTkFrame(self, fg_color=COLORS["card_bg"], corner_radius=20, border_width=1,
                             border_color=COLORS["border"], width=860, height=520)
        shell.place(relx=0.5, rely=0.5, anchor="center")
        shell.pack_propagate(False)

        # ---- Left editorial hero panel ----
        hero = ctk.CTkFrame(shell, fg_color=COLORS["sidebar"], corner_radius=16, width=370)
        hero.pack(side="left", fill="y", padx=10, pady=10)
        hero.pack_propagate(False)

        top_badge = ctk.CTkFrame(hero, fg_color=COLORS["sidebar_card"], corner_radius=10)
        top_badge.pack(anchor="w", padx=28, pady=(30, 18))
        ctk.CTkLabel(top_badge, text=f"EDITION {APP_VERSION}", font=font(11, "bold"),
                     text_color="#A5B4FC").pack(padx=12, pady=5)

        ctk.CTkLabel(hero, text="LibraryPro", font=font(30, "bold"), text_color="#FFFFFF",
                     anchor="w").pack(fill="x", padx=28)
        ctk.CTkLabel(hero, text=APP_NAME, font=font(14), text_color="#94A3B8",
                     anchor="w").pack(fill="x", padx=28, pady=(2, 22))

        ctk.CTkFrame(hero, height=1, fg_color="#1E293B").pack(fill="x", padx=28, pady=(0, 20))

        pillars = [
            ("BK", "Books & Categories", "ISBN-indexed inventory & stock locks"),
            ("ST", "Students & Circulation", "Borrowing limits & live due tracking"),
            ("FN", "Returns & Fine Ledger", "Automated overdue & payment audit"),
            ("ID", "Role-Based Staff", "Admin & Librarian accountability"),
        ]
        for icon, title, desc in pillars:
            row = ctk.CTkFrame(hero, fg_color="transparent")
            row.pack(fill="x", padx=28, pady=7)
            chip = ctk.CTkFrame(row, width=34, height=34, corner_radius=9, fg_color=COLORS["sidebar_card"])
            chip.pack(side="left")
            chip.pack_propagate(False)
            ctk.CTkLabel(chip, text=icon, font=font(11, "bold"), text_color="#A5B4FC").place(
                relx=0.5, rely=0.5, anchor="center")
            txt = ctk.CTkFrame(row, fg_color="transparent")
            txt.pack(side="left", padx=(12, 0))
            ctk.CTkLabel(txt, text=title, font=font(13, "bold"), text_color="#F8FAFC",
                         anchor="w").pack(anchor="w")
            ctk.CTkLabel(txt, text=desc, font=font(11), text_color="#94A3B8",
                         anchor="w").pack(anchor="w")

        ctk.CTkLabel(hero, text="MySQL Relational Schema  •  7 Core Entities", font=font(11),
                     text_color="#64748B").pack(side="bottom", anchor="w", padx=28, pady=22)

        # ---- Right sign-in form ----
        right = ctk.CTkFrame(shell, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True, padx=44, pady=36)

        Badge(right, "STAFF PORTAL", "primary").pack(anchor="w", pady=(10, 12))
        ctk.CTkLabel(right, text="Welcome back", font=font(26, "bold"), text_color=COLORS["text"],
                     anchor="w").pack(fill="x")
        ctk.CTkLabel(right, text="Sign in with your Admin or Librarian account", font=font(13),
                     text_color=COLORS["muted"], anchor="w").pack(fill="x", pady=(2, 26))

        self.username = LabeledEntry(right, "Username", "Enter username")
        self.username.pack(fill="x")
        self.password = LabeledEntry(right, "Password", "Enter password", show="\u2022")
        self.password.pack(fill="x", pady=(14, 0))

        self.show_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            right, text="Show password", variable=self.show_var, command=self._toggle_show,
            font=font(12), checkbox_width=18, checkbox_height=18, corner_radius=5,
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            border_color=COLORS["secondary"], text_color=COLORS["muted"]
        ).pack(anchor="w", pady=(12, 10))

        self.message = ctk.CTkLabel(right, text="", font=font(12, "bold"), text_color=COLORS["danger"],
                                    wraplength=360, anchor="w", justify="left")
        self.message.pack(fill="x", pady=(0, 8))

        self.button = make_button(right, "Sign In  \u2192", self._login, "primary", width=360, height=42)
        self.button.pack(fill="x", pady=(4, 0))

        ctk.CTkLabel(right, text="All issue, return and fine actions are logged to your account.",
                     font=font(11), text_color=COLORS["muted"]).pack(side="bottom", anchor="w")

        for widget in (self.username.entry, self.password.entry):
            widget.bind("<Return>", lambda _e: self._login())
        self.after(200, self.username.entry.focus_set)

    def _toggle_show(self):
        self.password.entry.configure(show="" if self.show_var.get() else "\u2022")

    def _login(self):
        remaining = self._locked_until - time.time()
        if remaining > 0:
            self.message.configure(text=f"Too many failed attempts. Try again in {int(remaining) + 1} seconds.")
            return
        username, password = self.username.get(), self.password.entry.get()
        if not username or not password:
            self.message.configure(text="Please enter both username and password.")
            return
        try:
            user = UserRepo.authenticate(username, password)
        except AppError as exc:
            self.message.configure(text=str(exc))
            return
        if user is None:
            self._failures += 1
            if self._failures >= MAX_ATTEMPTS:
                self._locked_until = time.time() + LOCK_SECONDS
                self._failures = 0
                self.message.configure(text=f"Too many failed attempts. Locked for {LOCK_SECONDS} seconds.")
            else:
                self.message.configure(
                    text=f"Invalid username or password. ({MAX_ATTEMPTS - self._failures} attempts left)")
            self.password.clear()
            return
        Session.login(user)
        self._on_success(user)
