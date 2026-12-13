"""Работа с SQLite: схема, запросы, бизнес-правила и транзакции."""
import hashlib
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from config import (
    DB_PATH,
    SCHEMA_PATH,
    SEED_PATH,
    VEHICLE_STATUS_LABELS,
    parse_date,
    parse_datetime,
    parse_time,
)


class BusinessError(Exception):
    """Ошибка бизнес-правила с понятным пользователю текстом."""


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


Q05_FREE_VEHICLES = """
SELECT v.id, v.plate_number, v.model, v.vehicle_type, v.capacity, v.load_capacity_t
FROM vehicles v
WHERE v.status <> 'maintenance'
  AND NOT EXISTS (
      SELECT 1 FROM trips t
      WHERE t.vehicle_id = v.id
        AND t.status IN ('planned', 'in_progress')
        AND t.planned_departure < ?
        AND t.planned_arrival > ?
  )
ORDER BY v.capacity DESC, v.plate_number
"""

Q06_FREE_DRIVERS = """
SELECT d.id, d.full_name, d.license_category, d.experience_years, d.max_hours_week,
       ROUND(COALESCE((
           SELECT SUM((julianday(t.planned_arrival) - julianday(t.planned_departure)) * 24)
           FROM trips t
           WHERE t.driver_id = d.id
             AND t.status IN ('planned', 'in_progress', 'completed')
             AND date(t.planned_departure) BETWEEN ? AND ?
       ), 0), 1) AS week_hours
FROM drivers d
WHERE d.status <> 'vacation'
  AND NOT EXISTS (
      SELECT 1 FROM trips t
      WHERE t.driver_id = d.id
        AND t.status IN ('planned', 'in_progress')
        AND t.planned_departure < ?
        AND t.planned_arrival > ?
  )
ORDER BY week_hours ASC, d.full_name
"""


class DatabaseManager:
    def __init__(self, db_path=None):
        self.db_path = Path(db_path) if db_path else DB_PATH
        self.conn = None

    # ------------------------------------------------------------------ база
    def connect(self):
        if self.conn is not None:
            return self.conn
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.isolation_level = None
        return self.conn

    def close(self):
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def init_db(self):
        conn = self.connect()
        has_schema = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'users'"
        ).fetchone()
        if not has_schema:
            conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            conn.executescript(SEED_PATH.read_text(encoding="utf-8"))
        return self

    def reset_db(self):
        self.close()
        for suffix in ("", "-journal", "-wal", "-shm"):
            path = Path(str(self.db_path) + suffix)
            if path.exists():
                path.unlink()
        return self.init_db()

    @contextmanager
    def _transaction(self):
        """Неделимая транзакция: BEGIN IMMEDIATE, COMMIT либо ROLLBACK."""
        conn = self.connect()
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except Exception:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")

    # -------------------------------------------------------------- служебные
    def _validate_request_input(self, requested_date, requested_time, passengers, cargo):
        try:
            day = parse_date(requested_date)
        except ValueError as exc:
            raise BusinessError(str(exc)) from exc
        try:
            parse_time(requested_time)
        except ValueError as exc:
            raise BusinessError(str(exc)) from exc
        if day < date.today():
            raise BusinessError("ПР-06: дата заявки не может быть раньше текущей даты.")
        try:
            passengers = int(passengers)
            cargo = float(cargo)
        except (TypeError, ValueError) as exc:
            raise BusinessError("Количество пассажиров и масса груза должны быть числами.") from exc
        if passengers < 0 or cargo < 0:
            raise BusinessError("ПР-06: количество пассажиров и масса груза не могут быть отрицательными.")
        if passengers == 0 and cargo == 0:
            raise BusinessError("Укажите количество пассажиров или массу груза.")
        return day, passengers, cargo

    @staticmethod
    def _week_bounds(day: date):
        start = day - timedelta(days=day.weekday())
        end = start + timedelta(days=6)
        return start.isoformat(), end.isoformat()

    @staticmethod
    def _stored_datetime(value):
        for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(value, pattern)
            except (TypeError, ValueError):
                continue
        raise BusinessError("Время в базе данных имеет неверный формат.")

    def _driver_week_hours(self, conn, driver_id, week_start, week_end):
        row = conn.execute(
            """SELECT COALESCE(SUM((julianday(planned_arrival) - julianday(planned_departure)) * 24), 0)
               FROM trips
               WHERE driver_id = ?
                 AND status IN ('planned', 'in_progress', 'completed')
                 AND date(planned_departure) BETWEEN ? AND ?""",
            (driver_id, week_start, week_end),
        ).fetchone()
        return round(float(row[0]), 2)

    @staticmethod
    def _overlap_exists(conn, column, resource_id, departure, arrival):
        row = conn.execute(
            f"""SELECT 1 FROM trips
                WHERE {column} = ?
                  AND status IN ('planned', 'in_progress')
                  AND planned_departure < ?
                  AND planned_arrival > ?
                LIMIT 1""",
            (resource_id, arrival, departure),
        ).fetchone()
        return row is not None

    # ----------------------------------------------------------- аутентификация
    def authenticate(self, login, password):
        row = self.connect().execute(
            """SELECT id, login, full_name, role
               FROM users
               WHERE login = ? AND password_hash = ? AND is_active = 1""",
            (login.strip(), hash_password(password)),
        ).fetchone()
        return dict(row) if row else None

    # ------------------------------------------------------------ справочники
    def get_customers(self, active_only=False):
        sql = """SELECT id, name, contact_person, phone, email, contract_number, is_active
                 FROM customers"""
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY name"
        return [dict(r) for r in self.connect().execute(sql).fetchall()]

    def get_routes(self):
        rows = self.connect().execute(
            """SELECT id, code, name, start_point, end_point, distance_km,
                      standard_duration_min, route_type, max_weight_t, notes
               FROM routes ORDER BY code"""
        ).fetchall()
        return [dict(r) for r in rows]

    def get_route_points(self, route_id):
        rows = self.connect().execute(
            """SELECT id, route_id, seq_no, point_name, arrival_offset_min, point_type
               FROM route_points WHERE route_id = ? ORDER BY seq_no""",
            (route_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_vehicles(self):
        rows = self.connect().execute(
            """SELECT id, plate_number, model, vehicle_type, capacity, load_capacity_t,
                      body_type, status, next_service_date
               FROM vehicles ORDER BY plate_number"""
        ).fetchall()
        return [dict(r) for r in rows]

    def get_drivers(self):
        rows = self.connect().execute(
            """SELECT id, full_name, phone, license_category, experience_years,
                      max_hours_week, status
               FROM drivers ORDER BY full_name"""
        ).fetchall()
        return [dict(r) for r in rows]

    def get_refusal_reasons(self, active_only=True):
        sql = "SELECT id, name, is_active FROM refusal_reasons"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY name"
        return [dict(r) for r in self.connect().execute(sql).fetchall()]

    def _write(self, sql, params):
        try:
            with self._transaction() as conn:
                cursor = conn.execute(sql, params)
                return cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise BusinessError(
                "Не удалось сохранить запись: нарушено ограничение уникальности или целостности."
            ) from exc

    @staticmethod
    def _required(value, field_name):
        text = str(value or "").strip()
        if not text:
            raise BusinessError(f"Поле «{field_name}» обязательно для заполнения.")
        return text

    @staticmethod
    def _number(value, field_name, minimum=0.0):
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise BusinessError(f"Поле «{field_name}» должно быть числом.") from exc
        if number <= minimum:
            raise BusinessError(f"Поле «{field_name}» должно быть больше {minimum:g}.")
        return number

    def create_customer(self, data):
        name = self._required(data.get("name"), "Наименование")
        contact = self._required(data.get("contact_person"), "Контактное лицо")
        phone = self._required(data.get("phone"), "Телефон")
        return self._write(
            """INSERT INTO customers (name, contact_person, phone, email, contract_number, is_active)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (name, contact, phone, data.get("email") or None,
             data.get("contract_number") or None, int(data.get("is_active", 1))),
        )

    def update_customer(self, customer_id, data):
        name = self._required(data.get("name"), "Наименование")
        contact = self._required(data.get("contact_person"), "Контактное лицо")
        phone = self._required(data.get("phone"), "Телефон")
        self._write(
            """UPDATE customers SET name = ?, contact_person = ?, phone = ?, email = ?,
                      contract_number = ?, is_active = ? WHERE id = ?""",
            (name, contact, phone, data.get("email") or None,
             data.get("contract_number") or None, int(data.get("is_active", 1)), customer_id),
        )

    def create_route(self, data):
        values = self._route_values(data)
        return self._write(
            """INSERT INTO routes (code, name, start_point, end_point, distance_km,
                      standard_duration_min, route_type, max_weight_t, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            values,
        )

    def update_route(self, route_id, data):
        values = self._route_values(data)
        self._write(
            """UPDATE routes SET code = ?, name = ?, start_point = ?, end_point = ?,
                      distance_km = ?, standard_duration_min = ?, route_type = ?,
                      max_weight_t = ?, notes = ? WHERE id = ?""",
            values + (route_id,),
        )

    def _route_values(self, data):
        max_weight = str(data.get("max_weight_t") or "").strip()
        if max_weight:
            max_weight = self._number(max_weight, "Максимальная масса")
        else:
            max_weight = None
        return (
            self._required(data.get("code"), "Код"),
            self._required(data.get("name"), "Название"),
            self._required(data.get("start_point"), "Начальный пункт"),
            self._required(data.get("end_point"), "Конечный пункт"),
            self._number(data.get("distance_km"), "Протяжённость"),
            int(self._number(data.get("standard_duration_min"), "Длительность")),
            self._required(data.get("route_type"), "Тип маршрута"),
            max_weight,
            data.get("notes") or None,
        )

    def create_vehicle(self, data):
        values = self._vehicle_values(data)
        return self._write(
            """INSERT INTO vehicles (plate_number, model, vehicle_type, capacity,
                      load_capacity_t, body_type, status, next_service_date)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            values,
        )

    def update_vehicle(self, vehicle_id, data):
        values = self._vehicle_values(data)
        self._write(
            """UPDATE vehicles SET plate_number = ?, model = ?, vehicle_type = ?, capacity = ?,
                      load_capacity_t = ?, body_type = ?, status = ?, next_service_date = ?
               WHERE id = ?""",
            values + (vehicle_id,),
        )

    def _vehicle_values(self, data):
        service_date = str(data.get("next_service_date") or "").strip()
        if service_date:
            try:
                parse_date(service_date)
            except ValueError as exc:
                raise BusinessError(str(exc)) from exc
        return (
            self._required(data.get("plate_number"), "Госномер"),
            self._required(data.get("model"), "Модель"),
            self._required(data.get("vehicle_type"), "Тип транспорта"),
            int(self._number(data.get("capacity"), "Вместимость")),
            self._number(data.get("load_capacity_t"), "Грузоподъёмность"),
            self._required(data.get("body_type"), "Тип кузова"),
            self._required(data.get("status"), "Статус"),
            service_date or None,
        )

    def create_driver(self, data):
        values = self._driver_values(data)
        return self._write(
            """INSERT INTO drivers (full_name, phone, license_category, experience_years,
                      max_hours_week, status) VALUES (?, ?, ?, ?, ?, ?)""",
            values,
        )

    def update_driver(self, driver_id, data):
        values = self._driver_values(data)
        self._write(
            """UPDATE drivers SET full_name = ?, phone = ?, license_category = ?,
                      experience_years = ?, max_hours_week = ?, status = ? WHERE id = ?""",
            values + (driver_id,),
        )

    def _driver_values(self, data):
        try:
            experience = int(data.get("experience_years", 0))
        except (TypeError, ValueError) as exc:
            raise BusinessError("Стаж должен быть целым числом.") from exc
        if experience < 0:
            raise BusinessError("Стаж не может быть отрицательным.")
        return (
            self._required(data.get("full_name"), "ФИО"),
            self._required(data.get("phone"), "Телефон"),
            self._required(data.get("license_category"), "Категория"),
            experience,
            int(self._number(data.get("max_hours_week"), "Норма часов")),
            self._required(data.get("status"), "Статус"),
        )

    # ---------------------------------------------------------------- заявки
    def search_requests(self, search="", status=""):
        search = (search or "").strip()
        status = (status or "").strip()
        rows = self.connect().execute(
            """SELECT r.id, r.request_number, r.requested_date, r.requested_time,
                      c.name AS customer_name, rt.name AS route_name,
                      r.passengers_count, r.cargo_weight_t, r.priority, r.status
               FROM requests r
               JOIN customers c ON c.id = r.customer_id
               JOIN routes rt ON rt.id = r.route_id
               WHERE (? = '' OR r.request_number LIKE '%' || ? || '%' OR c.name LIKE '%' || ? || '%')
                 AND (? = '' OR r.status = ?)
               ORDER BY r.requested_date DESC, r.requested_time DESC, r.id DESC""",
            (search, search, search, status, status),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_requests_for_date(self, requested_date):
        day = parse_date(requested_date).isoformat()
        rows = self.connect().execute(
            """SELECT r.id, r.request_number, r.requested_time, c.name AS customer_name,
                      rt.name AS route_name, r.passengers_count, r.cargo_weight_t, r.status
               FROM requests r
               JOIN customers c ON c.id = r.customer_id
               JOIN routes rt ON rt.id = r.route_id
               WHERE r.requested_date BETWEEN ? AND ?
                 AND r.status IN ('new', 'under_review')
               ORDER BY r.requested_time, r.id""",
            (day, day),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_request_card(self, request_id):
        row = self.connect().execute(
            """SELECT r.id, r.request_number, r.customer_id, r.route_id, r.requested_date,
                      r.requested_time, r.passengers_count, r.cargo_weight_t, r.cargo_description,
                      r.priority, r.status, r.created_at, r.comment,
                      c.name AS customer_name, c.contact_person, c.phone,
                      rt.code AS route_code, rt.name AS route_name, rt.distance_km,
                      rt.standard_duration_min, rt.max_weight_t, rt.route_type,
                      u.full_name AS dispatcher_name,
                      a.decision AS last_decision, a.reason AS last_reason,
                      a.decided_at AS last_decided_at
               FROM requests r
               JOIN customers c ON c.id = r.customer_id
               JOIN routes rt ON rt.id = r.route_id
               LEFT JOIN users u ON u.id = r.dispatcher_id
               LEFT JOIN approvals a ON a.id = (
                   SELECT a2.id FROM approvals a2 WHERE a2.request_id = r.id
                   ORDER BY a2.decided_at DESC, a2.id DESC LIMIT 1)
               WHERE r.id = ?""",
            (request_id,),
        ).fetchone()
        return dict(row) if row else None

    def get_request_details(self, request_id):
        row = self.connect().execute(
            "SELECT * FROM v_request_details WHERE id = ?", (request_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_approvals(self, request_id):
        rows = self.connect().execute(
            """SELECT a.id, a.decision, a.reason, a.decided_at, a.comment,
                      u.full_name AS dispatcher_name, rr.name AS reason_name
               FROM approvals a
               JOIN users u ON u.id = a.dispatcher_id
               LEFT JOIN refusal_reasons rr ON rr.id = a.reason_id
               WHERE a.request_id = ?
               ORDER BY a.decided_at DESC, a.id DESC""",
            (request_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_request_stats(self):
        row = self.connect().execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN status IN ('new', 'under_review') THEN 1 ELSE 0 END) AS in_review,
                      SUM(CASE WHEN status IN ('assigned', 'completed') THEN 1 ELSE 0 END) AS approved,
                      SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected
               FROM requests"""
        ).fetchone()
        return {
            "total": row["total"] or 0,
            "in_review": row["in_review"] or 0,
            "approved": row["approved"] or 0,
            "rejected": row["rejected"] or 0,
        }

    def create_request(self, customer_id, route_id, requested_date, requested_time,
                       passengers_count, cargo_weight_t, cargo_description,
                       priority, comment, dispatcher_id):
        day, passengers, cargo = self._validate_request_input(
            requested_date, requested_time, passengers_count, cargo_weight_t
        )
        if priority not in ("normal", "urgent"):
            raise BusinessError("Недопустимое значение приоритета.")
        placeholder = f"TMP-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        with self._transaction() as conn:
            cursor = conn.execute(
                """INSERT INTO requests (request_number, customer_id, route_id,
                          requested_date, requested_time, passengers_count, cargo_weight_t,
                          cargo_description, priority, status, dispatcher_id, comment)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)""",
                (placeholder, int(customer_id), int(route_id), day.isoformat(),
                 requested_time.strip(), passengers, cargo, cargo_description or None,
                 priority, dispatcher_id, comment or None),
            )
            request_id = cursor.lastrowid
            conn.execute(
                """UPDATE requests
                   SET request_number = 'ЗР-' || strftime('%Y','now') || '-' || printf('%04d', id)
                   WHERE id = ?""",
                (request_id,),
            )
        return request_id

    # ------------------------------------------------------- доступность
    def get_available_vehicles(self, request_id, departure, duration_minutes):
        request = self.get_request_card(request_id)
        if not request:
            raise BusinessError("Заявка не найдена.")
        try:
            start = parse_datetime(departure)
        except ValueError as exc:
            raise BusinessError(str(exc)) from exc
        end = start + timedelta(minutes=int(duration_minutes))
        departure_sql = start.strftime("%Y-%m-%d %H:%M")
        arrival_sql = end.strftime("%Y-%m-%d %H:%M")
        rows = self.connect().execute(
            """SELECT v.id, v.plate_number, v.model, v.vehicle_type, v.capacity,
                      v.load_capacity_t, v.status,
                      CASE WHEN EXISTS (
                          SELECT 1 FROM trips t
                          WHERE t.vehicle_id = v.id
                            AND t.status IN ('planned', 'in_progress')
                            AND t.planned_departure < ?
                            AND t.planned_arrival > ?
                      ) THEN 1 ELSE 0 END AS busy
               FROM vehicles v
               WHERE v.status <> 'maintenance'
               ORDER BY busy, v.capacity DESC, v.plate_number""",
            (arrival_sql, departure_sql),
        ).fetchall()
        max_route_weight = request["max_weight_t"] or 999999
        result = []
        for row in rows:
            item = dict(row)
            item["busy"] = bool(item["busy"])
            passengers_ok = request["passengers_count"] == 0 or \
                item["capacity"] >= request["passengers_count"]
            cargo_ok = request["cargo_weight_t"] == 0 or (
                item["load_capacity_t"] >= request["cargo_weight_t"]
                and max_route_weight >= request["cargo_weight_t"]
            )
            item["fits"] = passengers_ok and cargo_ok
            item["suitable"] = item["fits"] and not item["busy"]
            item["status_label"] = "Занят" if item["busy"] else VEHICLE_STATUS_LABELS.get(
                item["status"], item["status"])
            result.append(item)
        return result

    def get_available_drivers(self, request_id, departure, duration_minutes):
        if not self.get_request_card(request_id):
            raise BusinessError("Заявка не найдена.")
        try:
            start = parse_datetime(departure)
        except ValueError as exc:
            raise BusinessError(str(exc)) from exc
        end = start + timedelta(minutes=int(duration_minutes))
        departure_sql = start.strftime("%Y-%m-%d %H:%M")
        arrival_sql = end.strftime("%Y-%m-%d %H:%M")
        week_start, week_end = self._week_bounds(start.date())
        rows = self.connect().execute(
            """SELECT d.id, d.full_name, d.license_category, d.experience_years,
                      d.max_hours_week, d.status,
                      CASE WHEN EXISTS (
                          SELECT 1 FROM trips t
                          WHERE t.driver_id = d.id
                            AND t.status IN ('planned', 'in_progress')
                            AND t.planned_departure < ?
                            AND t.planned_arrival > ?
                      ) THEN 1 ELSE 0 END AS busy,
                      COALESCE((
                          SELECT SUM((julianday(t.planned_arrival) - julianday(t.planned_departure)) * 24)
                          FROM trips t
                          WHERE t.driver_id = d.id
                            AND t.status IN ('planned', 'in_progress', 'completed')
                            AND date(t.planned_departure) BETWEEN ? AND ?
                      ), 0) AS week_hours
               FROM drivers d
               WHERE d.status <> 'vacation'
               ORDER BY busy, d.full_name""",
            (arrival_sql, departure_sql, week_start, week_end),
        ).fetchall()
        duration_hours = int(duration_minutes) / 60
        result = []
        for row in rows:
            item = dict(row)
            item["busy"] = bool(item["busy"])
            item["week_hours"] = round(float(item["week_hours"]), 1)
            item["remaining_hours"] = round(item["max_hours_week"] - item["week_hours"], 1)
            item["fits"] = item["week_hours"] + duration_hours <= item["max_hours_week"] + 1e-9
            item["suitable"] = item["fits"] and not item["busy"]
            result.append(item)
        return result

    def query_free_vehicles(self, departure, arrival):
        rows = self.connect().execute(
            Q05_FREE_VEHICLES, (arrival, departure)
        ).fetchall()
        return [dict(r) for r in rows]

    def query_free_drivers(self, departure, arrival):
        try:
            week_start, week_end = self._week_bounds(parse_datetime(departure).date())
        except ValueError as exc:
            raise BusinessError(str(exc)) from exc
        rows = self.connect().execute(
            Q06_FREE_DRIVERS, (week_start, week_end, arrival, departure)
        ).fetchall()
        return [dict(r) for r in rows]

    # -------------------------------------------------------- согласование
    def approve_request(self, request_id, dispatcher_id, vehicle_id, driver_id,
                        departure, revenue):
        try:
            start = parse_datetime(departure)
            revenue_value = float(revenue)
        except ValueError as exc:
            raise BusinessError(str(exc)) from exc
        if revenue_value < 0:
            raise BusinessError("ПР-06: стоимость рейса не может быть отрицательной.")
        if start.date() < date.today():
            raise BusinessError("ПР-06: дата отправления не может быть раньше текущей даты.")

        with self._transaction() as conn:
            request = conn.execute(
                """SELECT r.id, r.status, r.requested_date, r.passengers_count,
                          r.cargo_weight_t, rt.standard_duration_min, rt.max_weight_t
                   FROM requests r JOIN routes rt ON rt.id = r.route_id
                   WHERE r.id = ?""",
                (request_id,),
            ).fetchone()
            if not request:
                raise BusinessError("Заявка не найдена.")
            if request["status"] not in ("new", "under_review"):
                raise BusinessError(
                    "ПР-01: согласовать можно только новую заявку или заявку на рассмотрении."
                )
            vehicle = conn.execute(
                "SELECT * FROM vehicles WHERE id = ?", (vehicle_id,)
            ).fetchone()
            if not vehicle:
                raise BusinessError("Транспортное средство не найдено.")
            if vehicle["status"] == "maintenance":
                raise BusinessError("Транспортное средство находится на обслуживании.")
            if request["passengers_count"] > vehicle["capacity"]:
                raise BusinessError(
                    f"ПР-02: вместимость транспорта ({vehicle['capacity']}) меньше "
                    f"числа пассажиров ({request['passengers_count']})."
                )
            max_weight = min(
                vehicle["load_capacity_t"],
                request["max_weight_t"] if request["max_weight_t"] else 999999,
            )
            if request["cargo_weight_t"] > max_weight:
                raise BusinessError(
                    f"ПР-02: грузоподъёмность ({vehicle['load_capacity_t']:.1f} т) или "
                    f"ограничение маршрута ({max_weight:.1f} т) меньше массы груза "
                    f"({request['cargo_weight_t']:.1f} т)."
                )
            arrival = start + timedelta(minutes=request["standard_duration_min"])
            departure_sql = start.strftime("%Y-%m-%d %H:%M")
            arrival_sql = arrival.strftime("%Y-%m-%d %H:%M")
            if self._overlap_exists(conn, "vehicle_id", vehicle_id, departure_sql, arrival_sql):
                raise BusinessError("ПР-03: у транспорта есть другой рейс на это время.")
            driver = conn.execute(
                "SELECT * FROM drivers WHERE id = ?", (driver_id,)
            ).fetchone()
            if not driver:
                raise BusinessError("Водитель не найден.")
            if driver["status"] == "vacation":
                raise BusinessError("Водитель находится в отпуске.")
            if self._overlap_exists(conn, "driver_id", driver_id, departure_sql, arrival_sql):
                raise BusinessError("ПР-03: у водителя есть другой рейс на это время.")
            week_start, week_end = self._week_bounds(start.date())
            worked = self._driver_week_hours(conn, driver_id, week_start, week_end)
            duration_hours = request["standard_duration_min"] / 60
            if worked + duration_hours > driver["max_hours_week"]:
                raise BusinessError(
                    f"ПР-04: недельная норма водителя превышена: {worked:.1f} + "
                    f"{duration_hours:.1f} ч больше {driver['max_hours_week']} ч."
                )
            conn.execute(
                """INSERT INTO approvals (request_id, dispatcher_id, decision, decided_at, comment)
                   VALUES (?, ?, 'approved', ?, ?)""",
                (request_id, dispatcher_id, datetime.now().strftime("%Y-%m-%d %H:%M"),
                 f"Рейс назначен на {departure_sql}"),
            )
            cursor = conn.execute(
                """INSERT INTO trips (request_id, vehicle_id, driver_id, planned_departure,
                          planned_arrival, status, revenue)
                   VALUES (?, ?, ?, ?, ?, 'planned', ?)""",
                (request_id, vehicle_id, driver_id, departure_sql, arrival_sql, revenue_value),
            )
            conn.execute(
                """UPDATE requests SET status = 'assigned', dispatcher_id = ? WHERE id = ?""",
                (dispatcher_id, request_id),
            )
            return cursor.lastrowid

    def reject_request(self, request_id, dispatcher_id, reason_id, reason, comment):
        reason_text = (reason or "").strip()
        if len(reason_text) < 5:
            raise BusinessError("ПР-05: причина отказа обязательна и должна содержать не менее 5 символов.")
        with self._transaction() as conn:
            request = conn.execute(
                "SELECT status FROM requests WHERE id = ?", (request_id,)
            ).fetchone()
            if not request:
                raise BusinessError("Заявка не найдена.")
            if request["status"] not in ("new", "under_review"):
                raise BusinessError("Отклонить можно только новую заявку или заявку на рассмотрении.")
            reason_row = conn.execute(
                "SELECT id FROM refusal_reasons WHERE id = ? AND is_active = 1", (reason_id,)
            ).fetchone()
            if not reason_row:
                raise BusinessError("Выберите причину отказа из справочника.")
            conn.execute(
                """INSERT INTO approvals (request_id, dispatcher_id, decision, reason_id,
                          reason, decided_at, comment)
                   VALUES (?, ?, 'rejected', ?, ?, ?, ?)""",
                (request_id, dispatcher_id, reason_id, reason_text,
                 datetime.now().strftime("%Y-%m-%d %H:%M"), comment or None),
            )
            conn.execute(
                "UPDATE requests SET status = 'rejected', dispatcher_id = ? WHERE id = ?",
                (dispatcher_id, request_id),
            )

    # ----------------------------------------------------------------- рейсы
    def get_trips(self, status=""):
        status = (status or "").strip()
        rows = self.connect().execute(
            """SELECT id, request_id, request_number, customer_name, route_name,
                      plate_number, vehicle_model, driver_name, planned_departure,
                      planned_arrival, actual_departure, actual_arrival, status,
                      revenue, fuel_cost
               FROM v_trip_schedule
               WHERE (? = '' OR status = ?)
               ORDER BY planned_departure DESC, id DESC""",
            (status, status),
        ).fetchall()
        return [dict(r) for r in rows]

    def start_trip(self, trip_id):
        with self._transaction() as conn:
            trip = conn.execute(
                """SELECT t.status, r.status AS request_status
                   FROM trips t JOIN requests r ON r.id = t.request_id WHERE t.id = ?""",
                (trip_id,),
            ).fetchone()
            if not trip:
                raise BusinessError("Рейс не найден.")
            if trip["status"] != "planned":
                raise BusinessError("Начать можно только запланированный рейс.")
            if trip["request_status"] != "assigned":
                raise BusinessError("Заявка не находится в статусе «Назначена».")
            conn.execute(
                """UPDATE trips SET status = 'in_progress', actual_departure = ?
                   WHERE id = ?""",
                (datetime.now().strftime("%Y-%m-%d %H:%M"), trip_id),
            )

    def complete_trip(self, trip_id, actual_arrival=None, revenue=None, fuel_cost=None):
        now = datetime.now().replace(second=0, microsecond=0)
        with self._transaction() as conn:
            trip = conn.execute(
                """SELECT status, actual_departure, revenue, fuel_cost
                   FROM trips WHERE id = ?""", (trip_id,)
            ).fetchone()
            if not trip:
                raise BusinessError("Рейс не найден.")
            if trip["status"] != "in_progress":
                raise BusinessError("Завершить можно только рейс, находящийся в пути.")
            if not trip["actual_departure"]:
                raise BusinessError("У рейса не зафиксировано время отправления.")
            departure = self._stored_datetime(trip["actual_departure"])
            if actual_arrival:
                try:
                    arrival = parse_datetime(actual_arrival)
                except ValueError as exc:
                    raise BusinessError(str(exc)) from exc
                if arrival <= departure:
                    raise BusinessError("Фактическое прибытие должно быть позже отправления.")
            else:
                arrival = now if now > departure else departure + timedelta(minutes=1)
            try:
                revenue_value = float(trip["revenue"] if revenue is None else revenue)
                fuel_value = float(trip["fuel_cost"] if fuel_cost is None else fuel_cost)
            except (TypeError, ValueError) as exc:
                raise BusinessError("Выручка и затраты должны быть числами.") from exc
            if revenue_value < 0 or fuel_value < 0:
                raise BusinessError("Выручка и затраты не могут быть отрицательными.")
            conn.execute(
                """UPDATE trips SET status = 'completed', actual_arrival = ?,
                          revenue = ?, fuel_cost = ? WHERE id = ?""",
                (arrival.strftime("%Y-%m-%d %H:%M"), revenue_value, fuel_value, trip_id),
            )
            conn.execute(
                """UPDATE requests SET status = 'completed'
                   WHERE id = (SELECT request_id FROM trips WHERE id = ?)""",
                (trip_id,),
            )

    def cancel_trip(self, trip_id):
        with self._transaction() as conn:
            trip = conn.execute(
                "SELECT status FROM trips WHERE id = ?", (trip_id,)
            ).fetchone()
            if not trip:
                raise BusinessError("Рейс не найден.")
            if trip["status"] not in ("planned", "in_progress"):
                raise BusinessError("Отменить можно только запланированный рейс или рейс в пути.")
            conn.execute("UPDATE trips SET status = 'cancelled' WHERE id = ?", (trip_id,))
            conn.execute(
                """UPDATE requests SET status = 'cancelled'
                   WHERE id = (SELECT request_id FROM trips WHERE id = ?)""",
                (trip_id,),
            )

    # --------------------------------------------------------------- отчёты
    def get_status_summary(self, date_from=None, date_to=None):
        rows = self.connect().execute(
            """SELECT status, COUNT(*) AS count
               FROM requests
               WHERE (? IS NULL OR requested_date BETWEEN ? AND ?)
               GROUP BY status ORDER BY count DESC, status""",
            (date_from, date_from, date_to),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_rejection_reasons(self, date_from=None, date_to=None):
        rows = self.connect().execute(
            """SELECT rr.name, COUNT(*) AS count
               FROM approvals a
               JOIN refusal_reasons rr ON rr.id = a.reason_id
               WHERE a.decision = 'rejected'
                 AND (? IS NULL OR date(a.decided_at) BETWEEN ? AND ?)
               GROUP BY rr.id, rr.name
               HAVING COUNT(*) > 0
               ORDER BY count DESC, rr.name""",
            (date_from, date_from, date_to),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_driver_month_load(self, month):
        rows = self.connect().execute(
            """SELECT d.id, d.full_name, COUNT(t.id) AS trips,
                      ROUND(SUM(CASE WHEN t.status = 'completed' AND t.actual_departure IS NOT NULL
                                     THEN (julianday(t.actual_arrival) - julianday(t.actual_departure)) * 24
                                     ELSE (julianday(t.planned_arrival) - julianday(t.planned_departure)) * 24
                                END), 1) AS hours
               FROM drivers d
               LEFT JOIN trips t ON t.driver_id = d.id
                    AND t.status IN ('planned', 'in_progress', 'completed')
                    AND strftime('%Y-%m', t.planned_departure) = ?
               GROUP BY d.id, d.full_name
               HAVING COUNT(t.id) > 0
               ORDER BY hours DESC""",
            (month,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_customers_above_average(self):
        rows = self.connect().execute(
            """WITH per_customer AS (
                   SELECT c.id, c.name, COUNT(r.id) AS requests_count
                   FROM customers c
                   JOIN requests r ON r.customer_id = c.id
                   GROUP BY c.id, c.name
               )
               SELECT id, name, requests_count
               FROM per_customer
               WHERE requests_count > (SELECT AVG(requests_count) FROM per_customer)
               ORDER BY requests_count DESC, name"""
        ).fetchall()
        return [dict(r) for r in rows]

    def report_requests(self, date_from, date_to):
        row = self.connect().execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN status IN ('assigned', 'completed') THEN 1 ELSE 0 END) AS approved,
                      SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected,
                      SUM(CASE WHEN status IN ('new', 'under_review') THEN 1 ELSE 0 END) AS in_review
               FROM requests WHERE requested_date BETWEEN ? AND ?""",
            (date_from, date_to),
        ).fetchone()
        total = row["total"] or 0
        approved = row["approved"] or 0
        rejected = row["rejected"] or 0
        in_review = row["in_review"] or 0
        avg_row = self.connect().execute(
            """SELECT AVG((julianday(a.decided_at) - julianday(r.created_at)) * 24) AS hours
               FROM approvals a JOIN requests r ON r.id = a.request_id
               WHERE date(a.decided_at) BETWEEN ? AND ?""",
            (date_from, date_to),
        ).fetchone()
        avg_hours = round(avg_row["hours"], 1) if avg_row["hours"] is not None else 0
        share = round(approved * 100 / total, 1) if total else 0
        return {
            "title": "Сводка по заявкам за период",
            "headers": ["Показатель", "Значение"],
            "rows": [
                ("Всего заявок", total),
                ("Согласовано", approved),
                ("Отклонено", rejected),
                ("На рассмотрении", in_review),
                ("Доля согласованных, %", share),
                ("Среднее время рассмотрения, ч", avg_hours),
            ],
        }

    def report_fleet(self, date_from, date_to):
        rows = self.connect().execute(
            """SELECT v.plate_number || ' ' || v.model AS vehicle,
                      d.full_name AS driver,
                      COUNT(t.id) AS trips,
                      ROUND(SUM((julianday(COALESCE(t.actual_arrival, t.planned_arrival))
                               - julianday(COALESCE(t.actual_departure, t.planned_departure))) * 24), 1) AS hours,
                      ROUND(SUM(rt.distance_km), 1) AS distance_km,
                      ROUND(SUM(t.revenue), 2) AS revenue,
                      ROUND(SUM(t.fuel_cost), 2) AS fuel_cost,
                      ROUND(SUM(t.revenue - t.fuel_cost), 2) AS profit
               FROM trips t
               JOIN requests r ON r.id = t.request_id
               JOIN routes rt ON rt.id = r.route_id
               JOIN vehicles v ON v.id = t.vehicle_id
               JOIN drivers d ON d.id = t.driver_id
               WHERE t.status <> 'cancelled'
                 AND date(t.planned_departure) BETWEEN ? AND ?
               GROUP BY v.id, v.plate_number, v.model, d.id, d.full_name
               ORDER BY trips DESC, vehicle""",
            (date_from, date_to),
        ).fetchall()
        return {
            "title": "Загрузка транспорта и водителей",
            "headers": ["Транспорт", "Водитель", "Рейсов", "Часы", "Пробег, км",
                        "Выручка, руб.", "Топливо, руб.", "Прибыль, руб."],
            "rows": [tuple(r) for r in rows],
        }

    def report_rejections(self, date_from, date_to):
        rows = self.get_rejection_reasons(date_from, date_to)
        total = sum(r["count"] for r in rows)
        data = [
            (r["name"], r["count"], round(r["count"] * 100 / total, 1) if total else 0)
            for r in rows
        ]
        return {
            "title": "Причины отказов",
            "headers": ["Причина отказа", "Количество", "Доля, %"],
            "rows": data,
        }

    # ------------------------------------------------------------ диагностика
    def explain_plan(self, sql, params=()):
        rows = self.connect().execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
        return [" | ".join(str(value) for value in row) for row in rows]
