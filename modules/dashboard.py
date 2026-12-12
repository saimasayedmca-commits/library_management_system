"""Dashboard: quick actions, live KPI cards, Matplotlib charts and recent activity."""
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from config.settings import COLORS
from database import DashboardRepo
from modules.widgets import (DataTable, Page, StatCard, font, handle_errors, is_dark, make_button,
                             make_panel, panel_title)
from utils import money

CHART_COLORS = ["#4F46E5", "#059669", "#0284C7", "#D97706", "#E11D48", "#7C3AED", "#0D9488", "#DB2777"]


class DashboardPage(Page):
    title = "Dashboard"
    subtitle = "Live overview of inventory, circulation, students and fines"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure((0, 1), weight=1, uniform="chart")

        # ---- Quick actions strip ----
        actions_bar = make_panel(self.scroll)
        actions_bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        inner_act = ctk.CTkFrame(actions_bar, fg_color="transparent")
        inner_act.pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(inner_act, text="Quick Actions", font=font(13, "bold"),
                     text_color=COLORS["text"]).pack(side="left", padx=(0, 12))
        shortcuts = [
            ("+ Issue Book", "Issue Books", "primary", 104),
            ("Return Book", "Return Books", "success", 108),
            ("+ Add Book", "Books", "outline", 98),
            ("+ Add Student", "Students", "outline", 112),
            ("Collect Fines", "Fine Management", "outline", 104),
        ]
        for label, target, kind, btn_w in shortcuts:
            make_button(
                inner_act, label, lambda t=target: self.controller.navigate(t),
                kind=kind, width=btn_w, height=34
            ).pack(side="left", padx=(0, 6))
        make_button(inner_act, "Refresh", self.refresh, "outline", width=84, height=34).pack(
            side="right")

        # ---- 6 KPI Cards (responsive 6x1 on wide, 3x2 at 1160px) ----
        self.cards_frame = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.cards_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        spec = [
            ("total_books", "Total Books", "BK", COLORS["primary"], COLORS["primary_soft"]),
            ("total_students", "Students", "ST", COLORS["success"], COLORS["success_soft"]),
            ("available_books", "Available", "AV", COLORS["info"], COLORS["info_soft"]),
            ("issued_books", "Issued", "IS", COLORS["warning"], COLORS["warning_soft"]),
            ("overdue_books", "Overdue", "OD", COLORS["danger"], COLORS["danger_soft"]),
            ("fines_collected", "Fines Collected", "FN", "#7C3AED", COLORS["primary_soft"]),
        ]
        self.cards = {}
        self._card_list = []
        self._card_cols = None
        for key, title, icon, accent, soft in spec:
            card = StatCard(self.cards_frame, title, icon, accent, soft_bg=soft)
            self.cards[key] = card
            self._card_list.append(card)
        self._layout_cards(3)
        self.cards_frame.bind("<Configure>", self._on_cards_resize)

        # ---- Charts ----
        self.chart_boxes = []
        chart_titles = ["Catalog Distribution by Category (copies)", "Circulation: Issued vs Returned (6 Months)"]
        for col, title in enumerate(chart_titles):
            panel = make_panel(self.scroll)
            panel.grid(row=2, column=col, sticky="nsew",
                       padx=(0 if col == 0 else 6, 6 if col == 0 else 0), pady=14)
            panel_title(panel, title).pack(anchor="w", padx=18, pady=(14, 0))
            box = ctk.CTkFrame(panel, fg_color="transparent", height=270)
            box.pack(fill="both", expand=True, padx=10, pady=8)
            box.pack_propagate(False)
            self.chart_boxes.append(box)

        # ---- Recent Activity ----
        activity = make_panel(self.scroll)
        activity.grid(row=3, column=0, columnspan=2, sticky="nsew")
        head = ctk.CTkFrame(activity, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(14, 6))
        panel_title(head, "Recent Circulation Activity (Issue & Return)").pack(side="left")
        ctk.CTkLabel(head, text="Latest 10 transactions across all staff", font=font(12),
                     text_color=COLORS["muted"]).pack(side="right")

        self.activity = DataTable(
            activity,
            [("activity_date", "Date", 100), ("activity", "Activity", 85),
             ("roll_number", "Roll No", 95), ("full_name", "Student", 170),
             ("title", "Book", 250), ("staff_name", "Handled By", 140)],
            height=8,
            tag_rule=lambda r: "success" if r["activity"] == "Returned" else None,
        )
        self.activity.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def _on_cards_resize(self, event):
        if event.width > 10:
            self._layout_cards(6 if event.width >= 960 else 3)

    def _layout_cards(self, cols):
        if cols == self._card_cols:
            return
        self._card_cols = cols
        for c in range(6):
            self.cards_frame.grid_columnconfigure(c, weight=1 if c < cols else 0,
                                                  uniform="card" if c < cols else "")
        for idx, card in enumerate(self._card_list):
            r, c = divmod(idx, cols)
            card.grid(
                row=r, column=c, sticky="nsew",
                padx=(0 if c == 0 else 5, 0 if c == cols - 1 else 5),
                pady=(0 if r == 0 else 8, 0),
            )

    def refresh(self, **_kwargs):
        with handle_errors(self):
            stats = DashboardRepo.stats()
            self.cards["total_books"].set(stats["total_books"], f"{stats['total_titles']} unique titles")
            self.cards["total_students"].set(stats["total_students"], "registered members")
            self.cards["available_books"].set(stats["available_books"], "copies on shelf")
            self.cards["issued_books"].set(stats["issued_books"], "currently checked out")
            self.cards["overdue_books"].set(stats["overdue_books"], "past due date")
            self.cards["fines_collected"].set(money(stats["fines_collected"]),
                                              f"{money(stats['fines_pending'])} pending")
            self.activity.set_data(DashboardRepo.recent_activity(10))
            self._draw_category_chart(DashboardRepo.category_distribution())
            self._draw_activity_chart(DashboardRepo.monthly_activity(6))

    # ---- charts --------------------------------------------------------
    @staticmethod
    def _style(fig, ax):
        dark = is_dark()
        face, text = ("#131C2E", "#CBD5E1") if dark else ("#FFFFFF", "#334155")
        grid_color = "#243249" if dark else "#E2E8F0"
        fig.patch.set_facecolor(face)
        ax.set_facecolor(face)
        ax.tick_params(colors=text, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(grid_color)
        ax.grid(axis="x" if ax.get_xlabel() == "copies" else "y", color=grid_color, linestyle="--",
                linewidth=0.7, alpha=0.7)
        ax.set_axisbelow(True)
        return text

    def _show(self, box, fig):
        for child in box.winfo_children():
            child.destroy()
        canvas = FigureCanvasTkAgg(fig, master=box)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def _draw_category_chart(self, data):
        fig = Figure(figsize=(5, 2.7), dpi=100)
        ax = fig.add_subplot(111)
        ax.set_xlabel("copies", fontsize=1)
        text = self._style(fig, ax)
        ax.set_xlabel("")
        if data:
            names = [
                (d["category_name"][:16] + "…") if len(d["category_name"]) > 17 else d["category_name"]
                for d in data
            ][::-1]
            values = [int(d["copies"]) for d in data][::-1]
            bars = ax.barh(names, values, height=0.62,
                           color=[CHART_COLORS[i % 8] for i in range(len(names))][::-1])
            ax.bar_label(bars, padding=4, fontsize=8, color=text)
            ax.set_xlim(0, max(values) * 1.18)
        else:
            ax.text(0.5, 0.5, "No books in catalog yet", ha="center", va="center", color=text,
                    transform=ax.transAxes)
        fig.tight_layout()
        self._show(self.chart_boxes[0], fig)

    def _draw_activity_chart(self, data):
        fig = Figure(figsize=(5, 2.7), dpi=100)
        ax = fig.add_subplot(111)
        text = self._style(fig, ax)
        positions = range(len(data["labels"]))
        width = 0.36
        ax.bar([p - width / 2 for p in positions], data["issued"], width, label="Issued", color="#4F46E5")
        ax.bar([p + width / 2 for p in positions], data["returned"], width, label="Returned", color="#059669")
        ax.set_xticks(list(positions))
        ax.set_xticklabels(data["labels"])
        ax.yaxis.get_major_locator().set_params(integer=True)
        legend = ax.legend(fontsize=8, frameon=False, loc="upper left")
        for label in legend.get_texts():
            label.set_color(text)
        fig.tight_layout()
        self._show(self.chart_boxes[1], fig)
