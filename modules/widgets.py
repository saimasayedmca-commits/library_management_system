"""Reusable GUI building blocks: buttons, cards, badges, tables, form fields, dialogs."""
from contextlib import contextmanager
import weakref
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk

from config.settings import COLORS, FONT_FAMILY
from exceptions import AppError
from utils import format_cell


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight=weight)


def is_dark() -> bool:
    return ctk.get_appearance_mode() == "Dark"


# --------------------------------------------------------------------------
# Message boxes
# --------------------------------------------------------------------------
def info(parent, message, title="Success"):
    messagebox.showinfo(title, message, parent=parent)


def error(parent, message, title="Error"):
    messagebox.showerror(title, message, parent=parent)


def warn(parent, message, title="Please check"):
    messagebox.showwarning(title, message, parent=parent)


def confirm(parent, message, title="Please confirm") -> bool:
    return messagebox.askyesno(title, message, parent=parent)


# --------------------------------------------------------------------------
# Buttons & badges
# --------------------------------------------------------------------------
def make_button(master, text, command, kind="primary", width=110, height=38, **kwargs):
    if kind == "outline":
        return ctk.CTkButton(
            master, text=text, command=command, width=width, height=height, corner_radius=10,
            fg_color="transparent", hover_color=COLORS["surface"], text_color=COLORS["text"],
            border_width=1, border_color=COLORS["border"], font=font(13, "bold"), **kwargs
        )
    palette = {
        "primary": (COLORS["primary"], COLORS["primary_hover"]),
        "success": (COLORS["success"], COLORS["success_hover"]),
        "danger": (COLORS["danger"], COLORS["danger_hover"]),
        "warning": (COLORS["warning"], COLORS["warning_hover"]),
        "secondary": (COLORS["secondary"], COLORS["secondary_hover"]),
    }[kind]
    return ctk.CTkButton(
        master, text=text, command=command, width=width, height=height, corner_radius=10,
        fg_color=palette[0], hover_color=palette[1], text_color="#FFFFFF",
        font=font(13, "bold"), **kwargs
    )


class Badge(ctk.CTkFrame):
    """Compact pill badge for statuses, counts and entity tags."""

    _TONES = {
        "primary": (COLORS["primary_soft"], ("#4338CA", "#A5B4FC")),
        "success": (COLORS["success_soft"], ("#047857", "#6EE7B7")),
        "warning": (COLORS["warning_soft"], ("#B45309", "#FCD34D")),
        "danger": (COLORS["danger_soft"], ("#BE123C", "#FDA4AF")),
        "info": (COLORS["info_soft"], ("#0369A1", "#7DD3FC")),
        "neutral": (COLORS["surface"], COLORS["muted"]),
    }

    def __init__(self, master, text="", tone="primary"):
        bg, fg = self._TONES.get(tone, self._TONES["neutral"])
        super().__init__(master, fg_color=bg, corner_radius=12)
        self.label = ctk.CTkLabel(self, text=text, font=font(11, "bold"), text_color=fg)
        self.label.pack(padx=10, pady=3)

    def set(self, text, tone=None):
        self.label.configure(text=str(text))
        if tone and tone in self._TONES:
            bg, fg = self._TONES[tone]
            self.configure(fg_color=bg)
            self.label.configure(text_color=fg)


class MiniStat(ctk.CTkFrame):
    """Compact inline KPI chip used in page header strips."""

    def __init__(self, master, label, value="0", tone="primary"):
        super().__init__(master, fg_color=COLORS["card_bg"], corner_radius=10,
                         border_width=1, border_color=COLORS["border"])
        dot_color = COLORS.get(tone, COLORS["primary"])
        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(padx=10, pady=5)
        ctk.CTkFrame(inner, width=8, height=8, corner_radius=4, fg_color=dot_color).pack(
            side="left", padx=(0, 7))
        ctk.CTkLabel(inner, text=f"{label}:", font=font(12), text_color=COLORS["muted"]).pack(side="left")
        self.val = ctk.CTkLabel(inner, text=str(value), font=font(13, "bold"), text_color=COLORS["text"])
        self.val.pack(side="left", padx=(5, 0))

    def set(self, value):
        self.val.configure(text=str(value))


# --------------------------------------------------------------------------
# Cards / panels / tabs
# --------------------------------------------------------------------------
def bind_wrap(container, *labels, pad=24, min_width=180):
    """Keep label wraplength synced with `container` width to avoid horizontal clipping."""
    def _on_resize(event):
        w = max(min_width, event.width - pad)
        for lbl in labels:
            lbl.configure(wraplength=w)

    container.bind("<Configure>", _on_resize, add="+")


def make_panel(master, **kwargs):
    return ctk.CTkFrame(master, fg_color=COLORS["card_bg"], corner_radius=14,
                        border_width=1, border_color=COLORS["border"], **kwargs)


def panel_title(master, text):
    return ctk.CTkLabel(master, text=text, font=font(15, "bold"), text_color=COLORS["text"], anchor="w")


def section_label(master, text):
    return ctk.CTkLabel(master, text=text.upper(), font=font(10, "bold"),
                        text_color=COLORS["muted"], anchor="w")


def make_tabs(master):
    tabs = ctk.CTkTabview(
        master,
        fg_color=COLORS["card_bg"],
        corner_radius=14,
        border_width=1,
        border_color=COLORS["border"],
        segmented_button_fg_color=("#475569", "#1E293B"),
        segmented_button_selected_color=("#4F46E5", "#4F46E5"),
        segmented_button_selected_hover_color=("#4338CA", "#4338CA"),
        segmented_button_unselected_color=("#475569", "#1E293B"),
        segmented_button_unselected_hover_color=("#334155", "#334155"),
        segmented_button_font=font(12, "bold"),
        text_color="#FFFFFF",
    )
    return tabs


class StatCard(ctk.CTkFrame):
    def __init__(self, master, title, icon, accent, soft_bg=None):
        super().__init__(master, fg_color=COLORS["card_bg"], corner_radius=14,
                         border_width=1, border_color=COLORS["border"])
        bar = ctk.CTkFrame(self, width=4, fg_color=accent, corner_radius=3)
        bar.pack(side="left", fill="y", padx=(10, 0), pady=12)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True, padx=(10, 12), pady=12)

        top = ctk.CTkFrame(body, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=title, font=font(12, "bold"), text_color=COLORS["muted"], anchor="w").pack(
            side="left")

        icon_chip = ctk.CTkFrame(top, width=32, height=26, corner_radius=8,
                                 fg_color=soft_bg or COLORS["surface"])
        icon_chip.pack(side="right")
        icon_chip.pack_propagate(False)
        ctk.CTkLabel(icon_chip, text=icon, font=font(10, "bold"), text_color=accent).place(
            relx=0.5, rely=0.5, anchor="center")

        self.value = ctk.CTkLabel(body, text="0", font=font(23, "bold"), text_color=COLORS["text"], anchor="w")
        self.value.pack(fill="x", pady=(4, 0))
        self.sub = ctk.CTkLabel(body, text="", font=font(11), text_color=COLORS["muted"], anchor="w")
        self.sub.pack(fill="x", pady=(1, 0))

    def set(self, value, sub=""):
        self.value.configure(text=str(value))
        self.sub.configure(text=sub)


# --------------------------------------------------------------------------
# Form fields
# --------------------------------------------------------------------------
class LabeledEntry(ctk.CTkFrame):
    def __init__(self, master, label, placeholder="", show=None):
        super().__init__(master, fg_color="transparent")
        ctk.CTkLabel(self, text=label, font=font(12, "bold"), text_color=COLORS["muted"],
                     anchor="w").pack(fill="x")
        self.entry = ctk.CTkEntry(
            self, placeholder_text=placeholder, height=38, corner_radius=10,
            border_width=1, border_color=COLORS["border"], fg_color=COLORS["surface"],
            text_color=COLORS["text"], placeholder_text_color=COLORS["muted"],
            font=font(13), show=show
        )
        self.entry.pack(fill="x", pady=(3, 0))

    def get(self) -> str:
        return self.entry.get().strip()

    def set(self, value):
        self.entry.delete(0, "end")
        self.entry.insert(0, "" if value is None else str(value))

    def clear(self):
        self.entry.delete(0, "end")

    def set_state(self, state):
        self.entry.configure(state=state)


class LabeledCombo(ctk.CTkFrame):
    def __init__(self, master, label, values, state="readonly"):
        super().__init__(master, fg_color="transparent")
        ctk.CTkLabel(self, text=label, font=font(12, "bold"), text_color=COLORS["muted"],
                     anchor="w").pack(fill="x")
        self.combo = ctk.CTkComboBox(
            self, values=values or [""], height=38, corner_radius=10,
            border_width=1, border_color=COLORS["border"], fg_color=COLORS["surface"],
            text_color=COLORS["text"], button_color=COLORS["border"],
            button_hover_color=COLORS["secondary"], dropdown_fg_color=COLORS["card_bg"],
            dropdown_hover_color=COLORS["surface"], dropdown_text_color=COLORS["text"],
            font=font(13), state=state, dropdown_font=font(13)
        )
        self.combo.pack(fill="x", pady=(3, 0))
        if values:
            self.combo.set(values[0])
        else:
            self.combo.set("")

    def get(self) -> str:
        return self.combo.get().strip()

    def set(self, value):
        self.combo.set("" if value is None else str(value))

    def set_values(self, values):
        self.combo.configure(values=values or [""])


class SearchBar(ctk.CTkFrame):
    """Entry that calls `command(text)` shortly after typing stops (debounced)."""

    def __init__(self, master, placeholder, command, width=320):
        super().__init__(master, fg_color="transparent")
        self._command = command
        self._job = None
        self.entry = ctk.CTkEntry(
            self, placeholder_text=placeholder, width=width, height=38,
            corner_radius=19, border_width=1, border_color=COLORS["border"],
            fg_color=COLORS["surface"], text_color=COLORS["text"],
            placeholder_text_color=COLORS["muted"], font=font(13)
        )
        self.entry.pack(side="left")
        make_button(self, "Clear", self.clear, "outline", width=68, height=38).pack(side="left", padx=(8, 0))
        self.entry.bind("<KeyRelease>", self._on_key)
        self.entry.bind("<Return>", lambda _e: self._fire())

    def _on_key(self, _event):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(300, self._fire)

    def _fire(self):
        self._job = None
        self._command(self.get())

    def get(self) -> str:
        return self.entry.get().strip()

    def set(self, text):
        self.entry.delete(0, "end")
        self.entry.insert(0, text)

    def clear(self):
        self.entry.delete(0, "end")
        self._fire()


# --------------------------------------------------------------------------
# Data table (ttk.Treeview styled to match the theme)
# --------------------------------------------------------------------------
def apply_tree_style():
    dark = is_dark()
    style = ttk.Style()
    style.theme_use("clam")
    bg, fg = ("#131C2E", "#E2E8F0") if dark else ("#FFFFFF", "#0F172A")
    head_bg, head_fg = ("#1E293B", "#CBD5E1") if dark else ("#F1F5F9", "#334155")
    style.configure("Library.Treeview", background=bg, fieldbackground=bg, foreground=fg,
                    rowheight=34, borderwidth=0, relief="flat", font=(FONT_FAMILY, 10))
    style.map("Library.Treeview", background=[("selected", "#4F46E5")],
              foreground=[("selected", "#FFFFFF")])
    style.configure("Library.Treeview.Heading", background=head_bg, foreground=head_fg,
                    font=(FONT_FAMILY, 10, "bold"), relief="flat", padding=(8, 8))
    style.map("Library.Treeview.Heading", background=[("active", "#334155" if dark else "#E2E8F0")])
    DataTable.restyle_all()


class DataTable(ctk.CTkFrame):
    """
    Scrollable, sortable table.
    columns: list of (key, heading, width). Rows are dicts keyed by `key`.
    tag_rule(row) may return 'danger', 'warning', or 'success' to colour a row.
    """
    _instances = weakref.WeakSet()

    def __init__(self, master, columns, height=10, on_select=None, on_double_click=None, tag_rule=None):
        super().__init__(master, fg_color="transparent")
        self._on_select, self._tag_rule = on_select, tag_rule
        self._rows = {}
        self._sort_reverse = False
        self.tree = ttk.Treeview(self, show="headings", height=height, selectmode="browse",
                                 style="Library.Treeview")
        vsb = ctk.CTkScrollbar(self, command=self.tree.yview)
        hsb = ctk.CTkScrollbar(self, orientation="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.set_columns(columns)
        self.tree.bind("<<TreeviewSelect>>", self._selected)
        if on_double_click:
            self.tree.bind("<Double-1>", lambda _e: on_double_click(self.selected()))
        DataTable._instances.add(self)
        self.restyle()

    def set_columns(self, columns):
        self.columns = columns
        self.tree["columns"] = [c[0] for c in columns]
        for key, heading, width in columns:
            self.tree.heading(key, text=heading, command=lambda k=key: self._sort(k))
            self.tree.column(key, width=width, minwidth=50, anchor="w", stretch=True)

    def restyle(self):
        dark = is_dark()
        try:
            self.tree.tag_configure("odd", background="#172236" if dark else "#F8FAFC")
            self.tree.tag_configure("even", background="#131C2E" if dark else "#FFFFFF")
            self.tree.tag_configure("danger", background="#4C0519" if dark else "#FFF1F2",
                                    foreground="#FDA4AF" if dark else "#9F1239")
            self.tree.tag_configure("warning", background="#451A03" if dark else "#FFFBEB",
                                    foreground="#FCD34D" if dark else "#92400E")
            self.tree.tag_configure("success", background="#064E3B" if dark else "#ECFDF5",
                                    foreground="#6EE7B7" if dark else "#065F46")
        except tk.TclError:
            pass

    @classmethod
    def restyle_all(cls):
        for table in list(cls._instances):
            try:
                table.restyle()
            except tk.TclError:
                pass

    def set_data(self, rows):
        self.tree.delete(*self.tree.get_children())
        self._rows = {}
        for index, row in enumerate(rows):
            tag = (self._tag_rule(row) if self._tag_rule else None) or ("odd" if index % 2 else "even")
            values = [format_cell(row.get(key)) for key, _h, _w in self.columns]
            iid = str(index)
            self.tree.insert("", "end", iid=iid, values=values, tags=(tag,))
            self._rows[iid] = row
        self._selected(None)

    def selected(self):
        chosen = self.tree.selection()
        return self._rows.get(chosen[0]) if chosen else None

    def clear_selection(self):
        self.tree.selection_remove(self.tree.selection())

    def _selected(self, _event):
        if self._on_select:
            self._on_select(self.selected())

    def _sort(self, key):
        items = [(self.tree.set(i, key), i) for i in self.tree.get_children("")]

        def sort_key(pair):
            text = pair[0].replace(",", "")
            try:
                return (0, float(text), "")
            except ValueError:
                return (1, 0, text.lower())

        items.sort(key=sort_key, reverse=self._sort_reverse)
        self._sort_reverse = not self._sort_reverse
        for position, (_v, iid) in enumerate(items):
            self.tree.move(iid, "", position)


# --------------------------------------------------------------------------
# Base class for pages
# --------------------------------------------------------------------------
class Page(ctk.CTkFrame):
    """Every page implements refresh(); `controller` is the MainLayout."""
    title = ""
    subtitle = ""

    def __init__(self, master, controller):
        super().__init__(master, fg_color="transparent")
        self.controller = controller

    def refresh(self, **kwargs):
        pass


class Dialog(ctk.CTkToplevel):
    def __init__(self, master, title, width, height):
        super().__init__(master)
        self.title(title)
        self.minsize(width, height)
        top = master.winfo_toplevel()
        if top.winfo_width() > 10 and top.winfo_height() > 10:
            x = top.winfo_rootx() + max(0, (top.winfo_width() - width) // 2)
            y = top.winfo_rooty() + max(0, (top.winfo_height() - height) // 2)
            self.geometry(f"{width}x{height}+{x}+{y}")
        else:
            self.geometry(f"{width}x{height}")
        self.transient(top)
        self.after(150, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_set()
        except tk.TclError:
            pass


@contextmanager
def handle_errors(parent):
    """Show expected errors (validation, business rules, DB) in a dialog instead of crashing."""
    try:
        yield
    except AppError as exc:
        error(parent, str(exc))
