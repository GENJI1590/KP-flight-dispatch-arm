"""Экран реестра заявок."""
import tkinter as tk
from tkinter import messagebox, ttk

from config import (
    COLORS,
    PRIORITY_LABELS,
    STATUS_LABELS,
    format_date,
)
from gui.dialogs import ApprovalDialog, RejectionDialog, RequestCardDialog, RequestDialog
from gui.styles import make_tree, stat_card


class RequestsFrame(ttk.Frame):
    def __init__(self, parent, db, user):
        super().__init__(parent, style="Page.TFrame")
        self.db = db
        self.user = user
        self.search_var = tk.StringVar()
        self.filter_var = tk.StringVar(value="Все статусы")
        self.stat_values = {}
        self.status_codes = {"Все статусы": ""}
        for code, label in STATUS_LABELS.items():
            self.status_codes[label] = code
        self._build()
        self.refresh()

    def _build(self):
        stats = ttk.Frame(self, style="Page.TFrame")
        stats.pack(fill="x")
        for index, (key, title) in enumerate((
            ("total", "Всего заявок"), ("in_review", "В работе"),
            ("approved", "Согласовано"), ("rejected", "Отклонено"),
        )):
            card, value = stat_card(stats, title)
            card.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 10, 0))
            stats.columnconfigure(index, weight=1)
            self.stat_values[key] = value
        self.stat_values["in_review"].configure(fg=COLORS["warning"])
        self.stat_values["approved"].configure(fg=COLORS["success"])
        self.stat_values["rejected"].configure(fg=COLORS["danger"])

        toolbar = ttk.Frame(self, style="Page.TFrame")
        toolbar.pack(fill="x", pady=(16, 10))
        ttk.Label(toolbar, text="Поиск", style="Form.TLabel").pack(side="left")
        search_entry = ttk.Entry(toolbar, textvariable=self.search_var, width=26)
        search_entry.pack(side="left", padx=(8, 6))
        search_entry.bind("<Return>", lambda _event: self.refresh())
        ttk.Button(toolbar, text="Найти", style="Secondary.TButton",
                   command=self.refresh).pack(side="left")
        ttk.Label(toolbar, text="Статус", style="Form.TLabel").pack(side="left", padx=(16, 0))
        status_box = ttk.Combobox(toolbar, textvariable=self.filter_var, state="readonly",
                                  width=20, values=list(self.status_codes))
        status_box.pack(side="left", padx=(8, 0))
        status_box.bind("<<ComboboxSelected>>", lambda _event: self.refresh())

        actions = ttk.Frame(toolbar, style="Page.TFrame")
        actions.pack(side="right")
        new_button = ttk.Button(actions, text="Новая заявка", style="Accent.TButton",
                                command=self.create_request)
        new_button.pack(side="left")
        approve_button = ttk.Button(actions, text="Согласовать", style="Secondary.TButton",
                                    command=self.approve_request)
        approve_button.pack(side="left", padx=8)
        reject_button = ttk.Button(actions, text="Отклонить", style="Danger.TButton",
                                   command=self.reject_request)
        reject_button.pack(side="left")
        ttk.Button(actions, text="Обновить", style="Secondary.TButton",
                   command=self.refresh).pack(side="left", padx=(8, 0))
        if self.user["role"] == "head":
            for button in (new_button, approve_button, reject_button):
                button.state(["disabled"])

        table_frame = ttk.Frame(self, style="Page.TFrame")
        table_frame.pack(fill="both", expand=True)
        box, self.tree = make_tree(
            table_frame,
            ("number", "date", "time", "customer", "route", "passengers", "cargo",
             "priority", "status"),
            ("№ заявки", "Дата", "Время", "Заказчик", "Маршрут", "Пасс.", "Груз, т",
             "Приоритет", "Статус"),
            (130, 95, 60, 250, 220, 75, 75, 90, 110),
        )
        box.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", self.open_card)

    def refresh(self):
        stats = self.db.get_request_stats()
        for key, label in self.stat_values.items():
            label.configure(text=str(stats[key]))
        status_code = self.status_codes.get(self.filter_var.get(), "")
        rows = self.db.search_requests(self.search_var.get(), status_code)
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                row["request_number"], format_date(row["requested_date"]), row["requested_time"],
                row["customer_name"], row["route_name"], row["passengers_count"],
                f"{row['cargo_weight_t']:.1f}",
                PRIORITY_LABELS.get(row["priority"], row["priority"]),
                STATUS_LABELS.get(row["status"], row["status"]),
            ))

    def _selected_id(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Выбор заявки", "Выберите заявку в таблице.")
            return None
        return int(selection[0])

    def create_request(self):
        RequestDialog(self.winfo_toplevel(), self.db, self.user, self.refresh)

    def _check_review_status(self, request_id):
        card = self.db.get_request_card(request_id)
        if card["status"] not in ("new", "under_review"):
            messagebox.showwarning(
                "Действие недоступно",
                "Согласовать или отклонить можно только новую заявку "
                "или заявку на рассмотрении.")
            return False
        return True

    def approve_request(self):
        request_id = self._selected_id()
        if request_id is None or not self._check_review_status(request_id):
            return
        ApprovalDialog(self.winfo_toplevel(), self.db, self.user, request_id, self.refresh)

    def reject_request(self):
        request_id = self._selected_id()
        if request_id is None or not self._check_review_status(request_id):
            return
        RejectionDialog(self.winfo_toplevel(), self.db, self.user, request_id, self.refresh)

    def open_card(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        RequestCardDialog(self.winfo_toplevel(), self.db, int(selection[0]))
