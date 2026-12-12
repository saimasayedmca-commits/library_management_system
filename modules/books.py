"""Book & category management (`books` and `categories` entities)."""
import customtkinter as ctk

import validators as check
from config.settings import COLORS
from database import BookRepo, CategoryRepo
from modules.widgets import (Badge, DataTable, Dialog, LabeledCombo, LabeledEntry, MiniStat, Page,
                             SearchBar, bind_wrap, confirm, font, handle_errors, info, make_button,
                             make_panel, panel_title, section_label, warn)


class CategoryDialog(Dialog):
    """Add, rename and delete book categories."""

    def __init__(self, master, on_change):
        super().__init__(master, "Manage Categories", 480, 540)
        self._on_change = on_change
        self.configure(fg_color=COLORS["page_bg"])

        wrap = make_panel(self)
        wrap.pack(fill="both", expand=True, padx=16, pady=16)

        head = ctk.CTkFrame(wrap, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(14, 6))
        panel_title(head, "Book Categories").pack(side="left")
        self.badge = Badge(head, "0 categories", "info")
        self.badge.pack(side="right")

        self.table = DataTable(wrap, [("category_id", "ID", 50), ("category_name", "Category", 240),
                                      ("book_count", "Titles", 75)],
                               height=10, on_select=self._select)
        self.table.pack(fill="both", expand=True, padx=14, pady=(4, 10))

        self.name = LabeledEntry(wrap, "Category name", "e.g. Chemistry")
        self.name.pack(fill="x", padx=16)

        row = ctk.CTkFrame(wrap, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=14)
        make_button(row, "Add", self._add, "success", width=88).pack(side="left")
        make_button(row, "Rename", self._rename, "primary", width=88).pack(side="left", padx=6)
        make_button(row, "Delete", self._delete, "danger", width=88).pack(side="left")
        make_button(row, "Close", self.destroy, "outline", width=80).pack(side="right")
        self._load()

    def _load(self):
        with handle_errors(self):
            rows = CategoryRepo.all()
            self.table.set_data(rows)
            self.badge.set(f"{len(rows)} categories")

    def _select(self, row):
        if row:
            self.name.set(row["category_name"])

    def _clean_name(self):
        return check.required(self.name.get(), "Category name", 80)

    def _add(self):
        with handle_errors(self):
            CategoryRepo.add(self._clean_name())
            self.name.clear()
            self._load()
            self._on_change()

    def _rename(self):
        with handle_errors(self):
            row = self.table.selected()
            if not row:
                warn(self, "Select a category in the table first.")
                return
            CategoryRepo.rename(row["category_id"], self._clean_name())
            self._load()
            self._on_change()

    def _delete(self):
        with handle_errors(self):
            row = self.table.selected()
            if not row:
                warn(self, "Select a category in the table first.")
                return
            if confirm(self, f"Delete category '{row['category_name']}'?"):
                CategoryRepo.delete(row["category_id"])
                self.name.clear()
                self._load()
                self._on_change()


class BooksPage(Page):
    title = "Books & Categories"
    subtitle = "Manage library catalog, ISBN inventory and category classification"

    def __init__(self, master, controller):
        super().__init__(master, controller)
        self.selected_id = None
        self.categories = {}
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- Top KPI Strip ----
        strip = ctk.CTkFrame(self, fg_color="transparent")
        strip.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        self.stat_titles = MiniStat(strip, "Titles", 0, "primary")
        self.stat_copies = MiniStat(strip, "Total Copies", 0, "info")
        self.stat_avail = MiniStat(strip, "Available", 0, "success")
        self.stat_out = MiniStat(strip, "Out of Stock", 0, "danger")
        self.stat_cats = MiniStat(strip, "Categories", 0, "warning")
        for chip in (self.stat_titles, self.stat_copies, self.stat_avail, self.stat_out, self.stat_cats):
            chip.pack(side="left", padx=(0, 6))
        make_button(strip, "Manage Categories", self._manage_categories, "outline", width=155, height=34).pack(
            side="right")

        # ---- Form (left) ----
        form = make_panel(self, width=320)
        form.grid(row=1, column=0, sticky="nsw", padx=(0, 14))
        form.grid_propagate(False)

        head = ctk.CTkFrame(form, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 4))
        panel_title(head, "Book Details").pack(side="left")
        self.mode_badge = Badge(head, "New Book", "info")
        self.mode_badge.pack(side="right")

        body = ctk.CTkScrollableFrame(form, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=8)

        section_label(body, "Book Identity").pack(fill="x", padx=10, pady=(6, 2))
        self.isbn = LabeledEntry(body, "ISBN *", "10 or 13 digits")
        self.book_title = LabeledEntry(body, "Title *", "Book title")
        self.author = LabeledEntry(body, "Author *", "Author name(s)")
        self.publisher = LabeledEntry(body, "Publisher", "Optional")
        self.year = LabeledEntry(body, "Publication year *", "e.g. 2021")
        for widget in (self.isbn, self.book_title, self.author, self.publisher, self.year):
            widget.pack(fill="x", padx=10, pady=4)

        section_label(body, "Classification & Stock").pack(fill="x", padx=10, pady=(10, 2))
        cat_row = ctk.CTkFrame(body, fg_color="transparent")
        cat_row.pack(fill="x", padx=10, pady=4)
        cat_row.grid_columnconfigure(0, weight=1)
        self.category = LabeledCombo(cat_row, "Category *", [])
        self.category.grid(row=0, column=0, sticky="ew")
        make_button(cat_row, "+", self._manage_categories, "outline", width=38, height=38).grid(
            row=0, column=1, sticky="s", padx=(6, 0))

        self.total = LabeledEntry(body, "Total quantity *", "e.g. 5")
        self.total.pack(fill="x", padx=10, pady=4)

        self.available_label = ctk.CTkLabel(body, text="Available copies match total on creation.",
                                            font=font(11), text_color=COLORS["muted"], anchor="w",
                                            justify="left")
        self.available_label.pack(fill="x", padx=12, pady=(4, 6))
        bind_wrap(body, self.available_label, pad=28, min_width=200)

        buttons = ctk.CTkFrame(form, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=14)
        buttons.grid_columnconfigure((0, 1), weight=1)
        make_button(buttons, "Add Book", self._add, "success").grid(row=0, column=0, padx=3, pady=3, sticky="ew")
        make_button(buttons, "Update", self._update, "primary").grid(row=0, column=1, padx=3, pady=3, sticky="ew")
        make_button(buttons, "Delete", self._delete, "danger").grid(row=1, column=0, padx=3, pady=3, sticky="ew")
        make_button(buttons, "Clear", self._clear, "outline").grid(row=1, column=1, padx=3, pady=3, sticky="ew")

        # ---- Table (right) ----
        right = make_panel(self)
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(right, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))
        top.grid_columnconfigure(0, weight=1)

        row_top = ctk.CTkFrame(top, fg_color="transparent")
        row_top.grid(row=0, column=0, sticky="ew")
        self.search = SearchBar(row_top, "Search title, author or ISBN...", lambda _t: self._load_table(),
                                width=240)
        self.search.pack(side="left")

        self.count_label = ctk.CTkLabel(row_top, text="", font=font(12), text_color=COLORS["muted"])
        self.count_label.pack(side="right")

        filter_box = ctk.CTkFrame(top, fg_color="transparent")
        filter_box.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ctk.CTkLabel(filter_box, text="Category:", font=font(12, "bold"),
                     text_color=COLORS["muted"]).pack(side="left", padx=(0, 8))
        self.filter_cat = ctk.CTkComboBox(
            filter_box, values=["All Categories"], width=210, height=34, corner_radius=10,
            border_width=1, border_color=COLORS["border"], fg_color=COLORS["surface"],
            text_color=COLORS["text"], button_color=COLORS["border"],
            button_hover_color=COLORS["secondary"], dropdown_fg_color=COLORS["card_bg"],
            dropdown_hover_color=COLORS["surface"], dropdown_text_color=COLORS["text"],
            font=font(12), state="readonly", dropdown_font=font(12),
            command=lambda _v: self._load_table()
        )
        self.filter_cat.set("All Categories")
        self.filter_cat.pack(side="left")

        self.table = DataTable(
            right,
            [("book_id", "ID", 45), ("isbn", "ISBN", 120), ("title", "Title", 230), ("author", "Author", 160),
             ("publisher", "Publisher", 125), ("category_name", "Category", 115), ("publication_year", "Year", 55),
             ("total_quantity", "Total", 55), ("available_quantity", "Available", 75)],
            on_select=self._on_select,
            tag_rule=lambda r: "danger" if r["available_quantity"] == 0 else None,
        )
        self.table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

    # ---- data ----------------------------------------------------------
    def refresh(self, **_kwargs):
        with handle_errors(self):
            self._load_categories()
            self._load_table()

    def _load_categories(self):
        rows = CategoryRepo.all()
        self.categories = {r["category_name"]: r["category_id"] for r in rows}
        names = list(self.categories)
        keep = self.category.get()
        self.category.set_values(names)
        self.category.set(keep if keep in self.categories else (names[0] if names else ""))

        filter_keep = self.filter_cat.get()
        filter_opts = ["All Categories"] + names
        self.filter_cat.configure(values=filter_opts)
        self.filter_cat.set(filter_keep if filter_keep in filter_opts else "All Categories")
        self.stat_cats.set(len(names))

    def _load_table(self, _term=None):
        with handle_errors(self):
            term = self.search.get()
            cat_name = self.filter_cat.get()
            cat_id = self.categories.get(cat_name) if cat_name != "All Categories" else None
            rows = BookRepo.list(term, category_id=cat_id)
            self.table.set_data(rows)
            self.count_label.configure(text=f"Showing {len(rows)} title(s)")

            all_books = BookRepo.list() if (term or cat_id is not None) else rows
            self.stat_titles.set(len(all_books))
            self.stat_copies.set(sum(int(b["total_quantity"]) for b in all_books))
            self.stat_avail.set(sum(int(b["available_quantity"]) for b in all_books))
            self.stat_out.set(sum(1 for b in all_books if int(b["available_quantity"]) == 0))

    def _manage_categories(self):
        CategoryDialog(self, self.refresh)

    # ---- form handling -------------------------------------------------
    def _on_select(self, row):
        if not row:
            return
        self.selected_id = row["book_id"]
        self.mode_badge.set(f"ID #{row['book_id']}", "primary")
        self.isbn.set(row["isbn"])
        self.book_title.set(row["title"])
        self.author.set(row["author"])
        self.publisher.set(row["publisher"])
        self.category.set(row["category_name"])
        self.year.set(row["publication_year"])
        self.total.set(row["total_quantity"])
        issued = int(row["total_quantity"]) - int(row["available_quantity"])
        self.available_label.configure(
            text=f"Available: {row['available_quantity']}  •  Issued: {issued}  •  Total: {row['total_quantity']}"
        )

    def _clear(self):
        self.selected_id = None
        self.mode_badge.set("New Book", "info")
        for field in (self.isbn, self.book_title, self.author, self.publisher, self.year, self.total):
            field.clear()
        self.available_label.configure(text="Available copies match total on creation.")
        self.table.clear_selection()

    def _collect(self) -> dict:
        category_name = self.category.get()
        if category_name not in self.categories:
            raise check.ValidationError("Please select a category (use Manage Categories to add one).")
        return {
            "isbn": check.isbn(self.isbn.get()),
            "title": check.required(self.book_title.get(), "Title"),
            "author": check.required(self.author.get(), "Author", 150),
            "publisher": check.optional(self.publisher.get(), "Publisher", 150) or None,
            "category_id": self.categories[category_name],
            "publication_year": check.publication_year(self.year.get()),
            "total_quantity": check.integer(self.total.get(), "Total quantity", 0, 100000),
        }

    def _add(self):
        with handle_errors(self):
            data = self._collect()
            BookRepo.add(data)
            info(self, f"Book '{data['title']}' was added.")
            self._clear()
            self._load_table()

    def _update(self):
        with handle_errors(self):
            if not self.selected_id:
                warn(self, "Select a book in the table first.")
                return
            data = self._collect()
            BookRepo.update(self.selected_id, data)
            info(self, f"Book '{data['title']}' was updated.")
            self._clear()
            self._load_table()

    def _delete(self):
        with handle_errors(self):
            if not self.selected_id:
                warn(self, "Select a book in the table first.")
                return
            if confirm(self, f"Delete '{self.book_title.get()}' permanently?"):
                BookRepo.delete(self.selected_id)
                info(self, "Book deleted.")
                self._clear()
                self._load_table()
