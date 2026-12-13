PRAGMA foreign_keys = ON;

-- Пользователи АРМ
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('dispatcher', 'head')),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- Заказчики перевозок
CREATE TABLE customers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    contact_person  TEXT NOT NULL,
    phone           TEXT NOT NULL,
    email           TEXT,
    contract_number TEXT UNIQUE,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- Маршруты
CREATE TABLE routes (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    code                  TEXT NOT NULL UNIQUE,
    name                  TEXT NOT NULL,
    start_point           TEXT NOT NULL,
    end_point             TEXT NOT NULL,
    distance_km           REAL NOT NULL CHECK (distance_km > 0),
    standard_duration_min INTEGER NOT NULL CHECK (standard_duration_min > 0),
    route_type            TEXT NOT NULL CHECK (route_type IN ('regular', 'charter', 'detour', 'oversized')),
    max_weight_t          REAL CHECK (max_weight_t IS NULL OR max_weight_t > 0),
    notes                 TEXT
);

-- Точки маршрута
CREATE TABLE route_points (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    route_id          INTEGER NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
    seq_no            INTEGER NOT NULL CHECK (seq_no > 0),
    point_name        TEXT NOT NULL,
    arrival_offset_min INTEGER NOT NULL DEFAULT 0 CHECK (arrival_offset_min >= 0),
    point_type        TEXT NOT NULL CHECK (point_type IN ('start', 'intermediate', 'finish')),
    UNIQUE (route_id, seq_no)
);

-- Транспортные средства
CREATE TABLE vehicles (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number     TEXT NOT NULL UNIQUE,
    model            TEXT NOT NULL,
    vehicle_type     TEXT NOT NULL CHECK (vehicle_type IN ('bus', 'truck', 'van')),
    capacity         INTEGER NOT NULL CHECK (capacity > 0),
    load_capacity_t  REAL NOT NULL CHECK (load_capacity_t > 0),
    body_type        TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'maintenance')),
    next_service_date TEXT
);

-- Водители
CREATE TABLE drivers (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name        TEXT NOT NULL,
    phone            TEXT NOT NULL UNIQUE,
    license_category TEXT NOT NULL,
    experience_years INTEGER NOT NULL CHECK (experience_years >= 0),
    max_hours_week   INTEGER NOT NULL DEFAULT 40 CHECK (max_hours_week > 0),
    status           TEXT NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'vacation'))
);

-- Справочник причин отказов
CREATE TABLE refusal_reasons (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- Заявки на нестандартные рейсы
CREATE TABLE requests (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    request_number   TEXT NOT NULL UNIQUE,
    customer_id      INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    route_id         INTEGER NOT NULL REFERENCES routes(id) ON DELETE RESTRICT,
    requested_date   TEXT NOT NULL CHECK (requested_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    requested_time   TEXT NOT NULL CHECK (requested_time GLOB '[0-2][0-9]:[0-5][0-9]'),
    passengers_count INTEGER NOT NULL DEFAULT 0 CHECK (passengers_count >= 0),
    cargo_weight_t   REAL NOT NULL DEFAULT 0 CHECK (cargo_weight_t >= 0),
    cargo_description TEXT,
    priority         TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal', 'urgent')),
    status           TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'under_review', 'assigned', 'rejected', 'completed', 'cancelled')),
    dispatcher_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    comment          TEXT,
    CHECK (passengers_count > 0 OR cargo_weight_t > 0)
);

-- Решения по заявкам
CREATE TABLE approvals (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id    INTEGER NOT NULL UNIQUE REFERENCES requests(id) ON DELETE CASCADE,
    dispatcher_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    decision      TEXT NOT NULL CHECK (decision IN ('approved', 'rejected')),
    reason_id     INTEGER REFERENCES refusal_reasons(id) ON DELETE RESTRICT,
    reason        TEXT,
    decided_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    comment       TEXT,
    CHECK (decision <> 'rejected' OR (reason_id IS NOT NULL AND length(trim(reason)) >= 5))
);

-- Рейсы
CREATE TABLE trips (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id       INTEGER NOT NULL UNIQUE REFERENCES requests(id) ON DELETE CASCADE,
    vehicle_id       INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE RESTRICT,
    driver_id        INTEGER NOT NULL REFERENCES drivers(id) ON DELETE RESTRICT,
    planned_departure TEXT NOT NULL,
    planned_arrival   TEXT NOT NULL,
    actual_departure  TEXT,
    actual_arrival    TEXT,
    status           TEXT NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'in_progress', 'completed', 'cancelled')),
    revenue          REAL NOT NULL DEFAULT 0 CHECK (revenue >= 0),
    fuel_cost        REAL NOT NULL DEFAULT 0 CHECK (fuel_cost >= 0),
    CHECK (planned_arrival > planned_departure),
    CHECK (actual_arrival IS NULL OR actual_departure IS NOT NULL),
    CHECK (actual_arrival IS NULL OR actual_departure IS NULL OR actual_arrival > actual_departure)
);

-- Представление: заявка с заказчиком, маршрутом, диспетчером и последним решением
CREATE VIEW v_request_details AS
SELECT
    r.id,
    r.request_number,
    r.customer_id,
    c.name AS customer_name,
    r.route_id,
    rt.code AS route_code,
    rt.name AS route_name,
    rt.route_type,
    r.requested_date,
    r.requested_time,
    r.passengers_count,
    r.cargo_weight_t,
    r.cargo_description,
    r.priority,
    r.status,
    r.dispatcher_id,
    u.full_name AS dispatcher_name,
    r.created_at,
    r.comment,
    (SELECT a.decision FROM approvals a
      WHERE a.request_id = r.id
      ORDER BY a.decided_at DESC, a.id DESC LIMIT 1) AS last_decision,
    (SELECT rr.name FROM approvals a
      JOIN refusal_reasons rr ON rr.id = a.reason_id
      WHERE a.request_id = r.id
      ORDER BY a.decided_at DESC, a.id DESC LIMIT 1) AS last_reason,
    (SELECT a.decided_at FROM approvals a
      WHERE a.request_id = r.id
      ORDER BY a.decided_at DESC, a.id DESC LIMIT 1) AS last_decided_at
FROM requests r
JOIN customers c ON c.id = r.customer_id
JOIN routes rt ON rt.id = r.route_id
LEFT JOIN users u ON u.id = r.dispatcher_id;

-- Представление: расписание рейсов
CREATE VIEW v_trip_schedule AS
SELECT
    t.id,
    t.request_id,
    r.request_number,
    c.name AS customer_name,
    rt.name AS route_name,
    rt.distance_km,
    t.vehicle_id,
    v.plate_number,
    v.model AS vehicle_model,
    t.driver_id,
    d.full_name AS driver_name,
    t.planned_departure,
    t.planned_arrival,
    t.actual_departure,
    t.actual_arrival,
    t.status,
    t.revenue,
    t.fuel_cost
FROM trips t
JOIN requests r ON r.id = t.request_id
JOIN customers c ON c.id = r.customer_id
JOIN routes rt ON rt.id = r.route_id
JOIN vehicles v ON v.id = t.vehicle_id
JOIN drivers d ON d.id = t.driver_id;

CREATE INDEX idx_requests_status_date ON requests(status, requested_date);
CREATE INDEX idx_requests_customer ON requests(customer_id);
CREATE INDEX idx_trips_vehicle_time ON trips(vehicle_id, planned_departure);
CREATE INDEX idx_trips_driver_time ON trips(driver_id, planned_departure);
CREATE INDEX idx_approvals_request ON approvals(request_id, decided_at);
