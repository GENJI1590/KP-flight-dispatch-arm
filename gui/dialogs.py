"""Диалоговые окна АРМ."""
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import messagebox, ttk

from config import (
    COLORS,
    DECISION_LABELS,
    DRIVER_STATUS_LABELS,
    PRIORITY_LABELS,
    ROUTE_TYPE_LABELS,
    STATUS_LABELS,
    VEHICLE_STATUS_LABELS,
    VEHICLE_TYPE_LABELS,
    format_date,
    format_datetime,
)
from database.db_manager import BusinessError
from gui.styles import FONT_BOLD, FONT_SMALL, center_window, make_tree


def _window(parent, title, width, height):
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=COLORS["bg"])
    win.transient(parent)
    win.resizable(False, False)
    center_window(win, width, height, parent)
    win.grab_set()
    win.focus_force()
    return win


def _label_to_code(mapping, text):
    return next((key for key, value in mapping.items() if value == text), None)


def _style_text(widget):
    widget.configure(bg="white", fg=COLORS["text"], font=("Segoe UI", 10), wrap="word",
                     relief="flat", highlightthickness=1,
                     highlightbackground=COLORS["border"], padx=8, pady=6)


def _add_row(parent, row, label, widget, hint=None):
    ttk.Label(parent, text=label, style="Form.TLabel").grid(
        row=row, column=0, sticky="w", padx=(0, 14), pady=5)
    widget.grid(row=row, column=1, sticky="ew", pady=5)
    if hint:
        ttk.Label(parent, text=hint, style="Hint.TLabel").grid(
            row=row + 1, column=1, sticky="w", pady=(0, 4))


def _buttons(parent, save_text, on_save, width=560):
    bar = ttk.Frame(parent, style="Page.TFrame")
    bar.pack(fill="x", padx=22, pady=(4, 18))
    ttk.Button(bar, text=save_text, style="Accent.TButton",
               command=on_save).pack(side="right")
    ttk.Button(bar, text="Отмена", style="Secondary.TButton",
               command=parent.destroy).pack(side="right", padx=(0, 10))


def _points_tree(parent, points, height=4):
    container, tree = make_tree(
        parent, ("seq", "point", "offset"),
        ("№", "Остановка", "+ мин"), (40, 240, 70), height=height)
    for point in points:
        tree.insert("", "end", values=(point["seq_no"], point["point_name"],
                                       point["arrival_offset_min"]))
    return container, tree


class RequestDialog:
    def __init__(self, parent, db, user, on_saved):
        self.db = db
        self.user = user
        self.on_saved = on_saved
        self.win = _window(parent, "Новая заявка", 640, 700)

        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="both", expand=True)

        self.customers = db.get_customers(active_only=True)
        self.routes = db.get_routes()
        customer_box = ttk.Combobox(form, state="readonly", width=38,
                                    values=[c["name"] for c in self.customers])
        route_box = ttk.Combobox(form, state="readonly", width=38,
                                 values=[f"{r['code']} - {r['name']}" for r in self.routes])
        _add_row(form, 0, "Заказчик", customer_box)
        _add_row(form, 1, "Маршрут", route_box)
        if self.customers:
            customer_box.current(0)
        if self.routes:
            route_box.current(0)

        date_var = tk.StringVar(value=(date.today() + timedelta(days=1)).isoformat())
        time_var = tk.StringVar(value="09:00")
        passengers_var = tk.StringVar(value="0")
        cargo_var = tk.StringVar(value="0")
        description_var = tk.StringVar()
        priority_box = ttk.Combobox(form, state="readonly", width=38,
                                    values=list(PRIORITY_LABELS.values()))
        priority_box.current(0)

        _add_row(form, 2, "Дата поездки", ttk.Entry(form, textvariable=date_var, width=40),
                 "Формат ГГГГ-ММ-ДД, не ранее текущей даты")
        _add_row(form, 4, "Время отправления", ttk.Entry(form, textvariable=time_var, width=40),
                 "Формат ЧЧ:ММ")
        _add_row(form, 6, "Пассажиры, чел.", ttk.Spinbox(form, from_=0, to=200,
                                                          textvariable=passengers_var, width=38))
        _add_row(form, 7, "Масса груза, т", ttk.Entry(form, textvariable=cargo_var, width=40))
        _add_row(form, 8, "Описание груза", ttk.Entry(form, textvariable=description_var, width=40))
        _add_row(form, 9, "Приоритет", priority_box)

        ttk.Label(form, text="Комментарий", style="Form.TLabel").grid(
            row=10, column=0, sticky="nw", padx=(0, 14), pady=5)
        comment = tk.Text(form, height=3, width=40)
        _style_text(comment)
        comment.grid(row=10, column=1, sticky="ew", pady=5)
        form.columnconfigure(1, weight=1)

        _buttons(self.win, "Создать заявку", lambda: self.save(
            customer_box, route_box, date_var, time_var, passengers_var, cargo_var,
            description_var, priority_box, comment))

    def save(self, customer_box, route_box, date_var, time_var, passengers_var,
             cargo_var, description_var, priority_box, comment):
        if customer_box.current() < 0 or route_box.current() < 0:
            messagebox.showwarning("Проверка данных", "Выберите заказчика и маршрут.", parent=self.win)
            return
        try:
            self.db.create_request(
                self.customers[customer_box.current()]["id"],
                self.routes[route_box.current()]["id"],
                date_var.get(), time_var.get(), passengers_var.get(), cargo_var.get(),
                description_var.get().strip(),
                _label_to_code(PRIORITY_LABELS, priority_box.get()),
                comment.get("1.0", "end").strip(),
                self.user["id"],
            )
        except (BusinessError, ValueError) as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.win)
            return
        self.on_saved()
        self.win.destroy()


class ApprovalDialog:
    def __init__(self, parent, db, user, request_id, on_saved):
        self.db = db
        self.user = user
        self.on_saved = on_saved
        self.request_id = request_id
        self.card = db.get_request_card(request_id)
        self.points = db.get_route_points(self.card["route_id"])
        self.vehicles = []
        self.drivers = []
        self.win = _window(parent, f"Согласование заявки {self.card['request_number']}", 1180, 800)

        root = ttk.Frame(self.win, style="Page.TFrame", padding=18)
        root.pack(fill="both", expand=True)
        root.grid_rowconfigure(2, weight=1)
        root.grid_columnconfigure(0, weight=1)

        details = tk.Frame(root, bg=COLORS["card"], highlightbackground=COLORS["border"],
                           highlightthickness=1)
        details.grid(row=0, column=0, sticky="ew")
        left = tk.Frame(details, bg=COLORS["card"])
        left.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        tk.Label(left, text=f"Заявка {self.card['request_number']}", bg=COLORS["card"],
                 fg=COLORS["text"], font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x")
        info = (
            f"Заказчик: {self.card['customer_name']}  |  Контакт: "
            f"{self.card['contact_person']}, {self.card['phone']}\n"
            f"Маршрут: {self.card['route_code']} - {self.card['route_name']}  |  "
            f"{self.card['distance_km']:.0f} км, {self.card['standard_duration_min']} мин\n"
            f"Дата и время: {format_date(self.card['requested_date'])} "
            f"{self.card['requested_time']}  |  Пассажиры: {self.card['passengers_count']}  |  "
            f"Груз: {self.card['cargo_weight_t']:.1f} т"
        )
        tk.Label(left, text=info, bg=COLORS["card"], fg=COLORS["muted"], justify="left",
                 anchor="w", font=FONT_SMALL).pack(fill="x", pady=(6, 0))

        right = tk.Frame(details, bg=COLORS["card"])
        right.pack(side="right", fill="y", padx=(8, 16), pady=12)
        tk.Label(right, text="Точки маршрута", bg=COLORS["card"], fg=COLORS["muted"],
                 font=FONT_BOLD, anchor="w").pack(fill="x")
        points_box, _points = _points_tree(right, self.points, height=4)
        points_box.pack(fill="both", expand=True, pady=(4, 0))

        controls = ttk.Frame(root, style="Page.TFrame")
        controls.grid(row=1, column=0, sticky="ew", pady=(12, 10))
        ttk.Label(controls, text="Отправление:", style="Form.TLabel").pack(side="left")
        self.date_var = tk.StringVar(value=self.card["requested_date"])
        ttk.Entry(controls, textvariable=self.date_var, width=14).pack(side="left", padx=(8, 6))
        self.time_var = tk.StringVar(value=self.card["requested_time"])
        ttk.Entry(controls, textvariable=self.time_var, width=8).pack(side="left", padx=(0, 6))
        ttk.Label(controls, text="ГГГГ-ММ-ДД ЧЧ:ММ", style="Hint.TLabel").pack(side="left")
        ttk.Button(controls, text="Проверить доступность", style="Secondary.TButton",
                   command=self.refresh_availability).pack(side="left", padx=(16, 0))
        self.availability_var = tk.StringVar(value="")
        ttk.Label(controls, textvariable=self.availability_var,
                  style="Status.TLabel").pack(side="left", padx=(16, 0))

        tables = ttk.Frame(root, style="Page.TFrame")
        tables.grid(row=2, column=0, sticky="nsew")
        tables.grid_columnconfigure(0, weight=1)
        tables.grid_columnconfigure(1, weight=1)
        tables.grid_rowconfigure(0, weight=1)

        vehicles_frame = ttk.LabelFrame(tables, text="Транспорт (доступность)")
        vehicles_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.vehicles_box, self.vehicles_tree = make_tree(
            vehicles_frame,
            ("plate", "model", "capacity", "load", "busy", "fit"),
            ("Госномер", "Модель", "Мест", "Тонн", "Занятость", "Годен"),
            (95, 140, 55, 55, 90, 55), height=7)
        self.vehicles_box.pack(fill="both", expand=True, padx=8, pady=8)

        drivers_frame = ttk.LabelFrame(tables, text="Водители (доступность)")
        drivers_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.drivers_box, self.drivers_tree = make_tree(
            drivers_frame,
            ("name", "category", "exp", "hours", "busy", "fit"),
            ("ФИО", "Кат.", "Стаж", "Часы/нед", "Занятость", "Годен"),
            (205, 45, 50, 75, 85, 55), height=7)
        self.drivers_box.pack(fill="both", expand=True, padx=8, pady=8)

        bottom = ttk.Frame(root, style="Page.TFrame")
        bottom.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        ttk.Label(bottom, text="Стоимость рейса, руб.:", style="Form.TLabel").pack(side="left")
        suggested = max(round(float(self.card["distance_km"]) * 2.4 / 10) * 10, 100)
        self.revenue_var = tk.StringVar(value=str(suggested))
        ttk.Entry(bottom, textvariable=self.revenue_var, width=12).pack(side="left", padx=(8, 0))
        ttk.Button(bottom, text="Согласовать и назначить", style="Accent.TButton",
                   command=self.approve).pack(side="right")
        ttk.Button(bottom, text="Отмена", style="Secondary.TButton",
                   command=self.win.destroy).pack(side="right", padx=(0, 10))

        self.refresh_availability()

    def _departure(self):
        return f"{self.date_var.get().strip()} {self.time_var.get().strip()}"

    def refresh_availability(self):
        duration = self.card["standard_duration_min"]
        try:
            self.vehicles = self.db.get_available_vehicles(
                self.request_id, self._departure(), duration)
            self.drivers = self.db.get_available_drivers(
                self.request_id, self._departure(), duration)
        except (BusinessError, ValueError) as exc:
            messagebox.showerror("Ошибка", str(exc), parent=self.win)
            return

        self.vehicles_tree.delete(*self.vehicles_tree.get_children())
        first_vehicle = None
        for vehicle in self.vehicles:
            item = self.vehicles_tree.insert("", "end", iid=str(vehicle["id"]), values=(
                vehicle["plate_number"], vehicle["model"], vehicle["capacity"],
                f"{vehicle['load_capacity_t']:.1f}",
                "Занят" if vehicle["busy"] else "Свободен",
                "Да" if vehicle["suitable"] else "Нет",
            ))
            if vehicle["suitable"] and first_vehicle is None:
                first_vehicle = item
        if first_vehicle:
            self.vehicles_tree.selection_set(first_vehicle)
            self.vehicles_tree.see(first_vehicle)

        self.drivers_tree.delete(*self.drivers_tree.get_children())
        first_driver = None
        for driver in self.drivers:
            item = self.drivers_tree.insert("", "end", iid=str(driver["id"]), values=(
                driver["full_name"], driver["license_category"], driver["experience_years"],
                f"{driver['week_hours']:.1f} / {driver['max_hours_week']}",
                "Занят" if driver["busy"] else "Свободен",
                "Да" if driver["suitable"] else "Нет",
            ))
            if driver["suitable"] and first_driver is None:
                first_driver = item
        if first_driver:
            self.drivers_tree.selection_set(first_driver)
            self.drivers_tree.see(first_driver)

        suitable_vehicles = sum(1 for v in self.vehicles if v["suitable"])
        suitable_drivers = sum(1 for d in self.drivers if d["suitable"])
        self.availability_var.set(
            f"Подходящих: транспорт {suitable_vehicles} из {len(self.vehicles)}, "
            f"водители {suitable_drivers} из {len(self.drivers)}")

    def approve(self):
        vehicle_selection = self.vehicles_tree.selection()
        driver_selection = self.drivers_tree.selection()
        if not vehicle_selection or not driver_selection:
            messagebox.showwarning("Проверка данных",
                                   "Выберите транспорт и водителя.", parent=self.win)
            return
        try:
            self.db.approve_request(
                self.request_id, self.user["id"], int(vehicle_selection[0]),
                int(driver_selection[0]), self._departure(), self.revenue_var.get())
        except (BusinessError, ValueError) as exc:
            messagebox.showerror("Не удалось согласовать", str(exc), parent=self.win)
            return
        messagebox.showinfo("Согласование",
                            "Заявка согласована, рейс назначен.", parent=self.win)
        self.on_saved()
        self.win.destroy()


class RejectionDialog:
    def __init__(self, parent, db, user, request_id, on_saved):
        self.db = db
        self.user = user
        self.on_saved = on_saved
        self.request_id = request_id
        self.card = db.get_request_card(request_id)
        self.reasons = db.get_refusal_reasons()
        self.win = _window(parent, f"Отказ по заявке {self.card['request_number']}", 600, 430)

        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=f"Заявка {self.card['request_number']}",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=f"{self.card['customer_name']} | {self.card['route_name']} | "
                              f"{format_date(self.card['requested_date'])}",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 14))

        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="both", expand=True)
        reason_box = ttk.Combobox(form, state="readonly", width=48,
                                  values=[r["name"] for r in self.reasons])
        if self.reasons:
            reason_box.current(0)
        _add_row(form, 0, "Причина отказа", reason_box)
        ttk.Label(form, text="Комментарий (обязательно, не менее 5 символов)",
                  style="Form.TLabel").grid(row=1, column=0, sticky="nw", padx=(0, 14), pady=5)
        comment = tk.Text(form, height=6, width=48)
        _style_text(comment)
        comment.grid(row=1, column=1, sticky="ew", pady=5)
        form.columnconfigure(1, weight=1)

        def reject():
            if reason_box.current() < 0:
                messagebox.showwarning("Проверка данных", "Выберите причину отказа.",
                                       parent=self.win)
                return
            text = comment.get("1.0", "end").strip()
            if len(text) < 5:
                messagebox.showwarning(
                    "Проверка данных",
                    "Причина отказа обязательна и должна содержать не менее 5 символов.",
                    parent=self.win)
                return
            try:
                self.db.reject_request(
                    self.request_id, self.user["id"],
                    self.reasons[reason_box.current()]["id"], text, None)
            except BusinessError as exc:
                messagebox.showerror("Ошибка", str(exc), parent=self.win)
                return
            self.on_saved()
            self.win.destroy()

        _buttons(self.win, "Отклонить", reject)


class RequestCardDialog:
    def __init__(self, parent, db, request_id):
        self.db = db
        self.card = db.get_request_card(request_id)
        self.points = db.get_route_points(self.card["route_id"])
        self.approvals = db.get_approvals(request_id)
        self.win = _window(parent, f"Заявка {self.card['request_number']}", 860, 740)

        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=f"Заявка {self.card['request_number']}",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=f"Статус: {STATUS_LABELS.get(self.card['status'], self.card['status'])}",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 12))

        card = tk.Frame(frame, bg=COLORS["card"], highlightbackground=COLORS["border"],
                        highlightthickness=1)
        card.pack(fill="x")
        details = tk.Frame(card, bg=COLORS["card"])
        details.pack(side="left", fill="both", expand=True, padx=16, pady=12)
        info = (
            f"Заказчик: {self.card['customer_name']}\n"
            f"Контакт: {self.card['contact_person']}, {self.card['phone']}\n"
            f"Маршрут: {self.card['route_code']} - {self.card['route_name']}\n"
            f"Дата и время: {format_date(self.card['requested_date'])} "
            f"{self.card['requested_time']}\n"
            f"Пассажиры: {self.card['passengers_count']} | "
            f"Груз: {self.card['cargo_weight_t']:.1f} т | "
            f"Приоритет: {PRIORITY_LABELS.get(self.card['priority'], self.card['priority'])}\n"
            f"Описание: {self.card['cargo_description'] or '-'}\n"
            f"Комментарий: {self.card['comment'] or '-'}\n"
            f"Диспетчер: {self.card['dispatcher_name'] or '-'} | "
            f"Создана: {format_datetime(self.card['created_at'])}"
        )
        tk.Label(details, text=info, bg=COLORS["card"], fg=COLORS["text"], justify="left",
                 anchor="w", font=FONT_SMALL).pack(fill="x")
        if self.card["last_decision"]:
            last = (f"Последнее решение: "
                    f"{DECISION_LABELS.get(self.card['last_decision'], self.card['last_decision'])}"
                    f" от {format_datetime(self.card['last_decided_at'])}")
            if self.card["last_reason"]:
                last += f"\nПричина: {self.card['last_reason']}"
            tk.Label(details, text=last, bg=COLORS["card"], fg=COLORS["accent"],
                     justify="left", anchor="w", font=FONT_SMALL).pack(fill="x", pady=(8, 0))

        right = tk.Frame(card, bg=COLORS["card"])
        right.pack(side="right", fill="y", padx=(8, 16), pady=12)
        tk.Label(right, text="Точки маршрута", bg=COLORS["card"], fg=COLORS["muted"],
                 font=FONT_BOLD).pack(anchor="w")
        points_box, _ = _points_tree(right, self.points, height=4)
        points_box.pack(fill="both", expand=True, pady=(4, 0))

        ttk.Label(frame, text="Решение по заявке", style="Form.TLabel").pack(
            anchor="w", pady=(14, 6))
        box, tree = make_tree(
            frame, ("date", "decision", "dispatcher", "reason"),
            ("Дата", "Решение", "Диспетчер", "Причина / комментарий"),
            (150, 120, 200, 320), height=5)
        box.pack(fill="both", expand=True)
        for item in self.approvals:
            tree.insert("", "end", values=(
                format_datetime(item["decided_at"]),
                DECISION_LABELS.get(item["decision"], item["decision"]),
                item["dispatcher_name"],
                item["reason"] or item["comment"] or "-",
            ))
        ttk.Button(frame, text="Закрыть", style="Secondary.TButton",
                   command=self.win.destroy).pack(anchor="e", pady=(12, 0))


class RouteDialog:
    def __init__(self, parent, db, on_saved, route=None):
        self.db = db
        self.on_saved = on_saved
        self.route = route
        self.win = _window(parent, "Маршрут", 620, 560)
        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="both", expand=True)

        code = tk.StringVar(value=route["code"] if route else "")
        name = tk.StringVar(value=route["name"] if route else "")
        start = tk.StringVar(value=route["start_point"] if route else "")
        end = tk.StringVar(value=route["end_point"] if route else "")
        distance = tk.StringVar(value=str(route["distance_km"]) if route else "")
        duration = tk.StringVar(value=str(route["standard_duration_min"]) if route else "")
        max_weight = tk.StringVar(
            value=str(route["max_weight_t"]) if route and route["max_weight_t"] else "")
        type_box = ttk.Combobox(form, state="readonly", width=38,
                                values=list(ROUTE_TYPE_LABELS.values()))
        type_box.current(list(ROUTE_TYPE_LABELS).index(route["route_type"]) if route else 0)

        _add_row(form, 0, "Код", ttk.Entry(form, textvariable=code, width=40))
        _add_row(form, 1, "Название", ttk.Entry(form, textvariable=name, width=40))
        _add_row(form, 2, "Начальный пункт", ttk.Entry(form, textvariable=start, width=40))
        _add_row(form, 3, "Конечный пункт", ttk.Entry(form, textvariable=end, width=40))
        _add_row(form, 4, "Протяжённость, км", ttk.Entry(form, textvariable=distance, width=40))
        _add_row(form, 5, "Длительность, мин", ttk.Entry(form, textvariable=duration, width=40))
        _add_row(form, 6, "Тип маршрута", type_box)
        _add_row(form, 7, "Макс. масса, т", ttk.Entry(form, textvariable=max_weight, width=40),
                 "Пусто, если ограничение не задано")
        ttk.Label(form, text="Примечание", style="Form.TLabel").grid(
            row=9, column=0, sticky="nw", padx=(0, 14), pady=5)
        notes = tk.Text(form, height=3, width=40)
        _style_text(notes)
        if route and route["notes"]:
            notes.insert("1.0", route["notes"])
        notes.grid(row=9, column=1, sticky="ew", pady=5)
        form.columnconfigure(1, weight=1)

        def save():
            data = {
                "code": code.get(), "name": name.get(), "start_point": start.get(),
                "end_point": end.get(), "distance_km": distance.get(),
                "standard_duration_min": duration.get(),
                "route_type": _label_to_code(ROUTE_TYPE_LABELS, type_box.get()),
                "max_weight_t": max_weight.get(),
                "notes": notes.get("1.0", "end").strip(),
            }
            try:
                if route:
                    self.db.update_route(route["id"], data)
                else:
                    self.db.create_route(data)
            except (BusinessError, ValueError) as exc:
                messagebox.showerror("Ошибка", str(exc), parent=self.win)
                return
            self.on_saved()
            self.win.destroy()

        _buttons(self.win, "Сохранить", save)


class VehicleDialog:
    def __init__(self, parent, db, on_saved, vehicle=None):
        self.db = db
        self.on_saved = on_saved
        self.vehicle = vehicle
        self.win = _window(parent, "Транспортное средство", 560, 540)
        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="both", expand=True)

        plate = tk.StringVar(value=vehicle["plate_number"] if vehicle else "")
        model = tk.StringVar(value=vehicle["model"] if vehicle else "")
        capacity = tk.StringVar(value=str(vehicle["capacity"]) if vehicle else "")
        load = tk.StringVar(value=str(vehicle["load_capacity_t"]) if vehicle else "")
        body = tk.StringVar(value=vehicle["body_type"] if vehicle else "")
        service = tk.StringVar(value=vehicle["next_service_date"] or "" if vehicle else "")
        type_box = ttk.Combobox(form, state="readonly", width=36,
                                values=list(VEHICLE_TYPE_LABELS.values()))
        type_box.current(list(VEHICLE_TYPE_LABELS).index(vehicle["vehicle_type"]) if vehicle else 0)
        status_box = ttk.Combobox(form, state="readonly", width=36,
                                  values=list(VEHICLE_STATUS_LABELS.values()))
        status_box.current(list(VEHICLE_STATUS_LABELS).index(vehicle["status"]) if vehicle else 0)

        _add_row(form, 0, "Госномер", ttk.Entry(form, textvariable=plate, width=38))
        _add_row(form, 1, "Модель", ttk.Entry(form, textvariable=model, width=38))
        _add_row(form, 2, "Тип", type_box)
        _add_row(form, 3, "Вместимость, мест", ttk.Entry(form, textvariable=capacity, width=38))
        _add_row(form, 4, "Грузоподъёмность, т", ttk.Entry(form, textvariable=load, width=38))
        _add_row(form, 5, "Тип кузова", ttk.Entry(form, textvariable=body, width=38))
        _add_row(form, 6, "Статус", status_box)
        _add_row(form, 7, "Следующее ТО", ttk.Entry(form, textvariable=service, width=38),
                 "Формат ГГГГ-ММ-ДД, можно пусто")
        form.columnconfigure(1, weight=1)

        def save():
            data = {
                "plate_number": plate.get(), "model": model.get(),
                "vehicle_type": _label_to_code(VEHICLE_TYPE_LABELS, type_box.get()),
                "capacity": capacity.get(), "load_capacity_t": load.get(),
                "body_type": body.get(),
                "status": _label_to_code(VEHICLE_STATUS_LABELS, status_box.get()),
                "next_service_date": service.get(),
            }
            try:
                if vehicle:
                    self.db.update_vehicle(vehicle["id"], data)
                else:
                    self.db.create_vehicle(data)
            except (BusinessError, ValueError) as exc:
                messagebox.showerror("Ошибка", str(exc), parent=self.win)
                return
            self.on_saved()
            self.win.destroy()

        _buttons(self.win, "Сохранить", save)


class DriverDialog:
    def __init__(self, parent, db, on_saved, driver=None):
        self.db = db
        self.on_saved = on_saved
        self.driver = driver
        self.win = _window(parent, "Водитель", 520, 470)
        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="both", expand=True)

        name = tk.StringVar(value=driver["full_name"] if driver else "")
        phone = tk.StringVar(value=driver["phone"] if driver else "")
        category = tk.StringVar(value=driver["license_category"] if driver else "D")
        experience = tk.StringVar(value=str(driver["experience_years"]) if driver else "0")
        max_hours = tk.StringVar(value=str(driver["max_hours_week"]) if driver else "40")
        status_box = ttk.Combobox(form, state="readonly", width=34,
                                  values=list(DRIVER_STATUS_LABELS.values()))
        status_box.current(list(DRIVER_STATUS_LABELS).index(driver["status"]) if driver else 0)

        _add_row(form, 0, "ФИО", ttk.Entry(form, textvariable=name, width=36))
        _add_row(form, 1, "Телефон", ttk.Entry(form, textvariable=phone, width=36))
        category_box = ttk.Combobox(form, state="readonly", width=34,
                                    values=["B", "C", "CE", "D"])
        category_box.set(category.get())
        _add_row(form, 2, "Категория", category_box)
        _add_row(form, 3, "Стаж, лет", ttk.Spinbox(form, from_=0, to=60,
                                                    textvariable=experience, width=34))
        _add_row(form, 4, "Норма часов в неделю",
                 ttk.Entry(form, textvariable=max_hours, width=36))
        _add_row(form, 5, "Статус", status_box)
        form.columnconfigure(1, weight=1)

        def save():
            data = {
                "full_name": name.get(), "phone": phone.get(),
                "license_category": category_box.get(), "experience_years": experience.get(),
                "max_hours_week": max_hours.get(),
                "status": _label_to_code(DRIVER_STATUS_LABELS, status_box.get()),
            }
            try:
                if driver:
                    self.db.update_driver(driver["id"], data)
                else:
                    self.db.create_driver(data)
            except (BusinessError, ValueError) as exc:
                messagebox.showerror("Ошибка", str(exc), parent=self.win)
                return
            self.on_saved()
            self.win.destroy()

        _buttons(self.win, "Сохранить", save)


class CustomerDialog:
    def __init__(self, parent, db, on_saved, customer=None):
        self.db = db
        self.on_saved = on_saved
        self.customer = customer
        self.win = _window(parent, "Заказчик", 560, 470)
        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="both", expand=True)

        name = tk.StringVar(value=customer["name"] if customer else "")
        contact = tk.StringVar(value=customer["contact_person"] if customer else "")
        phone = tk.StringVar(value=customer["phone"] if customer else "")
        email = tk.StringVar(value=customer["email"] or "" if customer else "")
        contract = tk.StringVar(value=customer["contract_number"] or "" if customer else "")
        active = tk.BooleanVar(value=bool(customer["is_active"]) if customer else True)

        _add_row(form, 0, "Наименование", ttk.Entry(form, textvariable=name, width=38))
        _add_row(form, 1, "Контактное лицо", ttk.Entry(form, textvariable=contact, width=38))
        _add_row(form, 2, "Телефон", ttk.Entry(form, textvariable=phone, width=38))
        _add_row(form, 3, "Электронная почта", ttk.Entry(form, textvariable=email, width=38))
        _add_row(form, 4, "Номер договора", ttk.Entry(form, textvariable=contract, width=38))
        ttk.Checkbutton(form, text="Действующий заказчик", variable=active).grid(
            row=5, column=1, sticky="w", pady=8)
        form.columnconfigure(1, weight=1)

        def save():
            data = {
                "name": name.get(), "contact_person": contact.get(), "phone": phone.get(),
                "email": email.get(), "contract_number": contract.get(),
                "is_active": 1 if active.get() else 0,
            }
            try:
                if customer:
                    self.db.update_customer(customer["id"], data)
                else:
                    self.db.create_customer(data)
            except (BusinessError, ValueError) as exc:
                messagebox.showerror("Ошибка", str(exc), parent=self.win)
                return
            self.on_saved()
            self.win.destroy()

        _buttons(self.win, "Сохранить", save)

class CompleteTripDialog:
    """Завершение рейса с фактическим временем и финансовыми итогами."""

    def __init__(self, parent, db, trip, on_saved):
        self.db = db
        self.trip = trip
        self.on_saved = on_saved
        self.win = _window(parent, "Завершение рейса", 560, 360)

        frame = ttk.Frame(self.win, style="Page.TFrame", padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=f"Рейс по заявке {trip['request_number']}",
                  style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=f"{trip['route_name']} | {trip['plate_number']} | "
                              f"{trip['driver_name']}",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 14))

        form = ttk.Frame(frame, style="Page.TFrame")
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        self.arrival_var = tk.StringVar(
            value=datetime.now().strftime("%Y-%m-%d %H:%M"))
        self.revenue_var = tk.StringVar(value=f"{trip['revenue']:.2f}")
        self.fuel_var = tk.StringVar(value=f"{trip['fuel_cost']:.2f}")

        _add_row(form, 0, "Фактическое прибытие",
                 ttk.Entry(form, textvariable=self.arrival_var), "Формат: ГГГГ-ММ-ДД ЧЧ:ММ")
        _add_row(form, 2, "Выручка, руб.",
                 ttk.Entry(form, textvariable=self.revenue_var))
        _add_row(form, 3, "Затраты на топливо, руб.",
                 ttk.Entry(form, textvariable=self.fuel_var))
        ttk.Label(frame, text="После завершения заявка получит статус «Выполнена», "
                              "а транспорт и водитель освободятся.",
                  style="Hint.TLabel").pack(anchor="w", pady=(10, 0))

        def save():
            try:
                self.db.complete_trip(
                    self.trip["id"], self.arrival_var.get(),
                    self.revenue_var.get(), self.fuel_var.get())
            except (BusinessError, ValueError) as exc:
                messagebox.showerror("Ошибка", str(exc), parent=self.win)
                return
            self.on_saved()
            self.win.destroy()

        _buttons(self.win, "Завершить рейс", save)
