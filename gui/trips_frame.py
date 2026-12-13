"""Экран рейсов."""
from tkinter import messagebox, ttk

from config import TRIP_STATUS_LABELS, format_datetime
from database.db_manager import BusinessError
from gui.dialogs import CompleteTripDialog
from gui.styles import make_tree


class TripsFrame(ttk.Frame):
    def __init__(self, parent, db, user):
        super().__init__(parent, style="Page.TFrame")
        self.db = db
        self.user = user
        self._build()
        self.refresh()

    def _build(self):
        toolbar = ttk.Frame(self, style="Page.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        ttk.Label(toolbar, text="Рейсы по назначенным заявкам", style="Muted.TLabel").pack(side="left")
        ttk.Button(toolbar, text="Обновить", style="Secondary.TButton",
                   command=self.refresh).pack(side="right")
        cancel_button = ttk.Button(toolbar, text="Отменить рейс", style="Danger.TButton",
                                   command=self.cancel_trip)
        cancel_button.pack(side="right", padx=(8, 0))
        complete_button = ttk.Button(toolbar, text="Завершить рейс", style="Secondary.TButton",
                                     command=self.complete_trip)
        complete_button.pack(side="right", padx=(8, 0))
        start_button = ttk.Button(toolbar, text="Начать рейс", style="Accent.TButton",
                                  command=self.start_trip)
        start_button.pack(side="right", padx=(8, 0))
        if self.user["role"] == "head":
            for button in (start_button, complete_button, cancel_button):
                button.state(["disabled"])

        box, self.tree = make_tree(
            self,
            ("id", "request", "customer", "route", "vehicle", "driver",
             "departure", "arrival", "status", "revenue"),
            ("№", "Заявка", "Заказчик", "Маршрут", "Транспорт", "Водитель",
             "Отправление", "Прибытие", "Статус", "Выручка"),
            (40, 95, 190, 130, 105, 180, 112, 112, 90, 80),
        )
        box.pack(fill="both", expand=True)
        self.tree.configure(style="Trips.Treeview")
        ttk.Label(self, text="Завершение рейса переводит заявку в статус «Выполнена» "
                             "и освобождает транспорт и водителя.",
                  style="Hint.TLabel").pack(anchor="w", pady=(8, 0))

    def refresh(self):
        rows = self.db.get_trips()
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                row["id"], row["request_number"], row["customer_name"], row["route_name"],
                row["plate_number"], row["driver_name"],
                format_datetime(row["planned_departure"]),
                format_datetime(row["planned_arrival"]),
                TRIP_STATUS_LABELS.get(row["status"], row["status"]),
                f"{row['revenue']:.2f}",
            ))

    def _selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("Выбор рейса", "Выберите рейс в таблице.")
            return None
        return int(selection[0])

    def start_trip(self):
        trip_id = self._selected()
        if trip_id is None:
            return
        if not messagebox.askyesno("Начало рейса", "Зафиксировать отправление рейса?",
                                   parent=self.winfo_toplevel()):
            return
        try:
            self.db.start_trip(trip_id)
        except BusinessError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.winfo_toplevel())
            return
        self.refresh()

    def complete_trip(self):
        trip_id = self._selected()
        if trip_id is None:
            return
        trip = next((t for t in self.db.get_trips() if t["id"] == trip_id), None)
        if trip is None:
            messagebox.showerror("Ошибка", "Рейс не найден.", parent=self.winfo_toplevel())
            return
        if trip["status"] != "in_progress":
            messagebox.showwarning("Завершение рейса",
                                   "Завершить можно только рейс, находящийся в пути.",
                                   parent=self.winfo_toplevel())
            return
        CompleteTripDialog(self.winfo_toplevel(), self.db, trip, self.refresh)

    def cancel_trip(self):
        trip_id = self._selected()
        if trip_id is None:
            return
        if not messagebox.askyesno("Отмена рейса",
                                   "Отменить рейс и связанную заявку?",
                                   parent=self.winfo_toplevel()):
            return
        try:
            self.db.cancel_trip(trip_id)
        except BusinessError as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.winfo_toplevel())
            return
        self.refresh()
