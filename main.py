"""
Library Management System - application entry point.

Run with:  python main.py
"""
from datetime import date
from tkinter import messagebox

import customtkinter as ctk

from config.settings import APP_NAME, APP_VERSION, COLORS, MIN_WINDOW_SIZE, WINDOW_SIZE
from database import Database, SettingsRepo
from exceptions import AppError
from modules.books import BooksPage
from modules.dashboard import DashboardPage
from modules.fines import FinesPage
from modules.issue_return import IssuePage, ReturnPage
from modules.login import LoginFrame
from modules.reports import ReportsPage
from modules.search import SearchPage
from modules.settings_page import SettingsPage
from modules.students import StudentsPage
from modules.users import UsersPage
from modules.widgets import apply_tree_style, bind_wrap, confirm, font, is_dark, make_button
from security import Session

NAV_SECTIONS = [
    ("OVERVIEW", [
        ("Dashboard", "Dashboard"),
    ]),
    ("CATALOG & MEMBERS", [
        ("Books & Categories", "Books"),
        ("Students", "Students"),
    ]),
    ("CIRCULATION", [
        ("Issue Books", "Issue Books"),
        ("Return Books", "Return Books"),
        ("Fine Management", "Fine Management"),
    ]),
    ("ADMINISTRATION", [
        ("Reports", "Reports"),
        ("Users & Staff", "Users & Staff"),
        ("Settings", "Settings"),
    ]),
]

PAGE_CLASSES = {
    "Dashboard": DashboardPage,
    "Books": BooksPage,
    "Students": StudentsPage,
    "Issue Books": IssuePage,
    "Return Books": ReturnPage,
    "Fine Management": FinesPage,
    "Reports": ReportsPage,
    "Users & Staff": UsersPage,
    "Settings": SettingsPage,
    "Search": SearchPage,
}


class MainLayout(ctk.CTkFrame):
    """Sidebar + header + stacked pages (only built after a successful login)."""

    def __init__(self, master, on_logout):
        super().__init__(master, fg_color=COLORS["page_bg"])
        self._on_logout = on_logout
        self.pages, self.nav_buttons, self.nav_indicators, self.current = {}, {}, {}, None
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_main_area()
        self.navigate("Dashboard")

    # ---- layout --------------------------------------------------------
    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, width=250, fg_color=COLORS["sidebar"], corner_radius=0)
        bar.grid(row=0, column=0, sticky="nsw")
        bar.grid_propagate(False)

        brand = ctk.CTkFrame(bar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(18, 10))
        ctk.CTkLabel(brand, text="LibraryPro", font=font(21, "bold"),
                     text_color="#FFFFFF").pack(anchor="w")
        ctk.CTkLabel(brand, text=f"Management Console  •  v{APP_VERSION}", font=font(11),
                     text_color="#94A3B8").pack(anchor="w", pady=(2, 0))

        ctk.CTkFrame(bar, height=1, fg_color="#1E293B").pack(fill="x", padx=16, pady=(0, 6))

        nav_scroll = ctk.CTkScrollableFrame(bar, fg_color="transparent")
        nav_scroll.pack(fill="both", expand=True, padx=6)

        for section_name, items in NAV_SECTIONS:
            ctk.CTkLabel(nav_scroll, text=section_name, font=font(10, "bold"),
                         text_color="#64748B", anchor="w").pack(fill="x", padx=14, pady=(8, 2))
            for label, key in items:
                row = ctk.CTkFrame(nav_scroll, fg_color="transparent")
                row.pack(fill="x", padx=6, pady=1)
                indicator = ctk.CTkFrame(row, width=4, height=22, corner_radius=2, fg_color="transparent")
                indicator.pack(side="left", padx=(0, 4))
                button = ctk.CTkButton(
                    row, text=label, anchor="w", height=36, corner_radius=10, font=font(13, "bold"),
                    fg_color="transparent", hover_color=COLORS["sidebar_hover"],
                    text_color="#E2E8F0", command=lambda k=key: self.navigate(k)
                )
                button.pack(side="left", fill="x", expand=True)
                self.nav_buttons[key] = button
                self.nav_indicators[key] = indicator

        # Bottom profile + logout card
        user = Session.user()
        initials = "".join(p[0].upper() for p in user["full_name"].split()[:2]) or "U"
        profile = ctk.CTkFrame(bar, fg_color=COLORS["sidebar_card"], corner_radius=12)
        profile.pack(side="bottom", fill="x", padx=14, pady=14)

        top_p = ctk.CTkFrame(profile, fg_color="transparent")
        top_p.pack(fill="x", padx=12, pady=(12, 8))
        avatar = ctk.CTkFrame(top_p, width=36, height=36, corner_radius=18, fg_color=COLORS["primary"])
        avatar.pack(side="left")
        avatar.pack_propagate(False)
        ctk.CTkLabel(avatar, text=initials, font=font(13, "bold"), text_color="#FFFFFF").place(
            relx=0.5, rely=0.5, anchor="center")

        info_p = ctk.CTkFrame(top_p, fg_color="transparent")
        info_p.pack(side="left", padx=(10, 0), fill="x", expand=True)
        ctk.CTkLabel(info_p, text=user["full_name"], font=font(12, "bold"),
                     text_color="#F8FAFC", anchor="w").pack(fill="x")
        ctk.CTkLabel(info_p, text=f"@{user['username']}  •  {user['role']}", font=font(11),
                     text_color="#94A3B8", anchor="w").pack(fill="x")

        ctk.CTkButton(
            profile, text="Sign Out", anchor="center", height=34, corner_radius=8,
            font=font(12, "bold"), fg_color=("#334155", "#1E293B"), hover_color=COLORS["danger_hover"],
            text_color="#FCA5A5", command=self.logout
        ).pack(fill="x", padx=12, pady=(0, 12))

    def _build_main_area(self):
        area = ctk.CTkFrame(self, fg_color="transparent")
        area.grid(row=0, column=1, sticky="nsew", padx=22, pady=(16, 18))
        area.grid_columnconfigure(0, weight=1)
        area.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(area, fg_color=COLORS["card_bg"], corner_radius=14,
                              border_width=1, border_color=COLORS["border"])
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.grid_columnconfigure(0, weight=1)

        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.grid(row=0, column=0, sticky="ew", padx=(18, 10), pady=12)
        self.title_label = ctk.CTkLabel(titles, text="", font=font(22, "bold"), text_color=COLORS["text"],
                                        anchor="w")
        self.title_label.pack(fill="x")
        self.subtitle_label = ctk.CTkLabel(titles, text="", font=font(12), text_color=COLORS["muted"],
                                           anchor="w", justify="left")
        self.subtitle_label.pack(fill="x")
        bind_wrap(titles, self.subtitle_label, pad=8, min_width=160)

        tools = ctk.CTkFrame(header, fg_color="transparent")
        tools.grid(row=0, column=1, sticky="e", padx=(0, 18), pady=12)
        self.global_search = ctk.CTkEntry(
            tools, width=215, height=38, corner_radius=19, font=font(13),
            border_width=1, border_color=COLORS["border"], fg_color=COLORS["surface"],
            text_color=COLORS["text"], placeholder_text_color=COLORS["muted"],
            placeholder_text="Search books, students, ISBN..."
        )
        self.global_search.pack(side="left")
        self.global_search.bind("<Return>", lambda _e: self._global_search())
        make_button(tools, "Search", self._global_search, "primary", width=76, height=38).pack(
            side="left", padx=(8, 8))

        self.theme_btn = make_button(
            tools, "Dark" if not is_dark() else "Light",
            self._toggle_theme, "outline", width=56, height=38
        )
        self.theme_btn.pack(side="left", padx=(0, 8))

        date_pill = ctk.CTkFrame(tools, fg_color=COLORS["surface"], corner_radius=10)
        date_pill.pack(side="left")
        ctk.CTkLabel(date_pill, text=date.today().strftime("%a, %d %b %Y"), font=font(12, "bold"),
                     text_color=COLORS["muted"]).pack(padx=10, pady=8)

        self.container = ctk.CTkFrame(area, fg_color="transparent")
        self.container.grid(row=1, column=0, sticky="nsew")
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

    # ---- navigation & actions ------------------------------------------
    def _get_page(self, name):
        if name not in self.pages:
            page = PAGE_CLASSES[name](self.container, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[name] = page
        return self.pages[name]

    def navigate(self, name, **kwargs):
        if not Session.is_authenticated():  # guard: no access without login
            self._on_logout(force=True)
            return
        page = self._get_page(name)
        self.current = name
        page.tkraise()
        self.title_label.configure(text=page.title or name)
        self.subtitle_label.configure(text=page.subtitle)
        for key, button in self.nav_buttons.items():
            active = key == name
            button.configure(
                fg_color=COLORS["sidebar_active"] if active else "transparent",
                text_color="#FFFFFF" if active else "#CBD5E1",
            )
            self.nav_indicators[key].configure(fg_color="#A5B4FC" if active else "transparent")
        try:
            page.refresh(**kwargs)
        except AppError as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _toggle_theme(self):
        next_mode = "Light" if is_dark() else "Dark"
        try:
            SettingsRepo.set_many({"theme": next_mode})
        except AppError:
            pass
        self.sync_theme(next_mode)

    def sync_theme(self, mode=None):
        if mode is not None:
            ctk.set_appearance_mode(mode)
        apply_tree_style()
        self.theme_btn.configure(text="Light" if is_dark() else "Dark")
        if "Dashboard" in self.pages:
            self.pages["Dashboard"].refresh()
        if "Settings" in self.pages and mode is not None:
            self.pages["Settings"].theme.set(mode)

    def _global_search(self):
        term = self.global_search.get().strip()
        if term:
            self.navigate("Search", query=term)

    def refresh_current(self):
        if self.current:
            self.navigate(self.current)

    def logout(self):
        if confirm(self, "Do you want to log out?", "Logout"):
            self._on_logout()


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry(WINDOW_SIZE)
        self.minsize(*MIN_WINDOW_SIZE)
        ctk.set_default_color_theme("blue")
        self._connect_and_apply_theme()
        self.screen = None
        self.show_login()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def _connect_and_apply_theme(self):
        while True:
            try:
                Database.test_connection()
                ctk.set_appearance_mode(SettingsRepo.get_all()["theme"])
                break
            except AppError as exc:
                if not messagebox.askretrycancel("Database connection problem", f"{exc}\n\nRetry?"):
                    self.destroy()
                    raise SystemExit(1)
        apply_tree_style()

    def _swap(self, frame):
        if self.screen is not None:
            self.screen.destroy()
        self.screen = frame
        frame.pack(fill="both", expand=True)

    def show_login(self):
        Session.logout()
        self._swap(LoginFrame(self, self.show_main))

    def show_main(self, _user=None):
        self._swap(MainLayout(self, self._logout))

    def _logout(self, force=False):
        self.show_login()


if __name__ == "__main__":
    App().mainloop()
