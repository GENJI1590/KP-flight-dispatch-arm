"""Экран справочников."""
from tkinter import messagebox, ttk

from config import (
    DRIVER_STATUS_LABELS,
    ROUTE_TYPE_LABELS,
    VEHICLE_STATUS_LABELS,
    VEHICLE_TYPE_LABELS,
    format_date,
)
from gui.dialogs import CustomerDialog, DriverDialog, RouteDialog, VehicleDialog
from gui.styles import make_tree


class ReferenceFrame(ttk.Frame):
    def __init__(self, parent, db, user):
        super().__init__(parent, style="Page.TFrame")
        self.db = db
        self.user = user
        self.routes = []
        self.vehicles = []
        self.drivers = []
        self.customers = []
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, pady=(8, 0))
        self._build_routes()
        self._build_vehicles()
        self._build_drivers()
        self._build_customers()
        self.reload()

    def _tab(self, title, add_command, edit_command):
        frame = ttk.Frame(self.notebook, style="Page.TFrame", padding=12)
        self.notebook.add(frame, text=title)
        bar = ttk.Frame(frame, style="Page.TFrame")
        bar.pack(fill="x", pady=(0, 8))
        add_button = ttk.Button(bar, text="Добавить", style="Accent.TButton",
                                command=add_command)
        add_button.pack(side="left")
        edit_button = ttk.Button(bar, text="Изменить", style="Secondary.TButton",
                                 command=edit_command)
        edit_button.pack(side="left", padx=(8, 0))
        if self.user["role"] == "head":
            add_button.state(["disabled"])
            edit_button.state(["disabled"])
        return frame

    def _build_routes(self):
        frame = self._tab("Маршруты", self.add_route, self.edit_route)
        box, self.routes_tree = make_tree(
            frame,
            ("code", "name", "start", "end", "distance", "duration", "type", "weight"),
            ("Код", "Название", "Начало", "Конец", "Км", "Мин", "Тип", "Макс. т"),
            (80, 280, 130, 130, 70, 70, 120, 80),
        )
        box.pack(fill="both", expand=True)

    def _build_vehicles(self):
        frame = self._tab("Транспорт", self.add_vehicle, self.edit_vehicle)
        box, self.vehicles_tree = make_tree(
            frame,
            ("plate", "model", "type", "capacity", "load", "body", "status", "service"),
            ("Госномер", "Модель", "Тип", "Мест", "Тонн", "Кузов", "Статус", "ТО"),
            (100, 180, 100, 65, 65, 200, 130, 100),
        )
        box.pack(fill="both", expand=True)

    def _build_drivers(self):
        frame = self._tab("Водители", self.add_driver, self.edit_driver)
        box, self.drivers_tree = make_tree(
            frame,
            ("name", "phone", "category", "experience", "hours", "status"),
            ("ФИО", "Телефон", "Категория", "Стаж, лет", "Норма часов", "Статус"),
            (240, 150, 90, 80, 110, 130),
        )
        box.pack(fill="both", expand=True)

    def _build_customers(self):
        frame = self._tab("Заказчики", self.add_customer, self.edit_customer)
        box, self.customers_tree = make_tree(
            frame,
            ("name", "contact", "phone", "email", "contract", "active"),
            ("Наименование", "Контактное лицо", "Телефон", "Почта", "Договор", "Активен"),
            (270, 170, 140, 170, 120, 80),
        )
        box.pack(fill="both", expand=True)

    def reload(self):
        self.routes = self.db.get_routes()
        self.vehicles = self.db.get_vehicles()
        self.drivers = self.db.get_drivers()
        self.customers = self.db.get_customers()

        self.routes_tree.delete(*self.routes_tree.get_children())
        for row in self.routes:
            self.routes_tree.insert("", "end", iid=str(row["id"]), values=(
                row["code"], row["name"], row["start_point"], row["end_point"],
                f"{row['distance_km']:.0f}", row["standard_duration_min"],
                ROUTE_TYPE_LABELS.get(row["route_type"], row["route_type"]),
                f"{row['max_weight_t']:.0f}" if row["max_weight_t"] else "-",
            ))

        self.vehicles_tree.delete(*self.vehicles_tree.get_children())
        for row in self.vehicles:
            self.vehicles_tree.insert("", "end", iid=str(row["id"]), values=(
                row["plate_number"], row["model"],
                VEHICLE_TYPE_LABELS.get(row["vehicle_type"], row["vehicle_type"]),
                row["capacity"], f"{row['load_capacity_t']:.1f}", row["body_type"],
                VEHICLE_STATUS_LABELS.get(row["status"], row["status"]),
                format_date(row["next_service_date"]) or "-",
            ))

        self.drivers_tree.delete(*self.drivers_tree.get_children())
        for row in self.drivers:
            self.drivers_tree.insert("", "end", iid=str(row["id"]), values=(
                row["full_name"], row["phone"], row["license_category"],
                row["experience_years"], row["max_hours_week"],
                DRIVER_STATUS_LABELS.get(row["status"], row["status"]),
            ))

        self.customers_tree.delete(*self.customers_tree.get_children())
        for row in self.customers:
            self.customers_tree.insert("", "end", iid=str(row["id"]), values=(
                row["name"], row["contact_person"], row["phone"], row["email"] or "-",
                row["contract_number"] or "-", "Да" if row["is_active"] else "Нет",
            ))

    @staticmethod
    def _selected(tree, message):
        selection = tree.selection()
        if not selection:
            messagebox.showwarning("Выбор записи", message)
            return None
        return int(selection[0])

    @staticmethod
    def _find(rows, record_id):
        return next((row for row in rows if row["id"] == record_id), None)

    def add_route(self):
        RouteDialog(self.winfo_toplevel(), self.db, self.reload)

    def edit_route(self):
        route_id = self._selected(self.routes_tree, "Выберите маршрут для изменения.")
        if route_id is not None:
            RouteDialog(self.winfo_toplevel(), self.db, self.reload,
                        self._find(self.routes, route_id))

    def add_vehicle(self):
        VehicleDialog(self.winfo_toplevel(), self.db, self.reload)

    def edit_vehicle(self):
        vehicle_id = self._selected(self.vehicles_tree, "Выберите транспорт для изменения.")
        if vehicle_id is not None:
            VehicleDialog(self.winfo_toplevel(), self.db, self.reload,
                          self._find(self.vehicles, vehicle_id))

    def add_driver(self):
        DriverDialog(self.winfo_toplevel(), self.db, self.reload)

    def edit_driver(self):
        driver_id = self._selected(self.drivers_tree, "Выберите водителя для изменения.")
        if driver_id is not None:
            DriverDialog(self.winfo_toplevel(), self.db, self.reload,
                         self._find(self.drivers, driver_id))

    def add_customer(self):
        CustomerDialog(self.winfo_toplevel(), self.db, self.reload)

    def edit_customer(self):
        customer_id = self._selected(self.customers_tree, "Выберите заказчика для изменения.")
        if customer_id is not None:
            CustomerDialog(self.winfo_toplevel(), self.db, self.reload,
                           self._find(self.customers, customer_id))
