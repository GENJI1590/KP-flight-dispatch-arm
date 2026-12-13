"""Общие настройки и справочные соответствия приложения."""
from datetime import date, datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database" / "bts.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
SEED_PATH = BASE_DIR / "database" / "seed_data.sql"
EXPORT_DIR = BASE_DIR / "exports"

APP_TITLE = "АРМ диспетчера согласования нестандартных рейсов"
COMPANY_NAME = "БелТрансСервис"
WINDOW_WIDTH = 1440
WINDOW_HEIGHT = 900

COLORS = {
    "bg": "#F4F6F8",
    "sidebar": "#1F2D3D",
    "sidebar_hover": "#2A3B4F",
    "accent": "#2F6FED",
    "accent_dark": "#255BC4",
    "card": "#FFFFFF",
    "border": "#DCE3EC",
    "text": "#1F2D3D",
    "muted": "#6B7A8C",
    "danger": "#C0392B",
    "success": "#1E8449",
    "warning": "#B9770E",
    "table_head": "#E8EDF5",
    "table_alt": "#F8FAFC",
}

STATUS_LABELS = {
    "new": "Новая",
    "under_review": "На рассмотрении",
    "assigned": "Назначена",
    "rejected": "Отклонена",
    "completed": "Выполнена",
    "cancelled": "Отменена",
}
REQUEST_STATUSES = list(STATUS_LABELS.keys())

TRIP_STATUS_LABELS = {
    "planned": "Запланирован",
    "in_progress": "В пути",
    "completed": "Завершён",
    "cancelled": "Отменён",
}

PRIORITY_LABELS = {"normal": "Обычный", "urgent": "Срочный"}
ROUTE_TYPE_LABELS = {
    "regular": "Регулярный",
    "charter": "Чартерный",
    "detour": "Объездной",
    "oversized": "Негабаритный",
}
VEHICLE_TYPE_LABELS = {"bus": "Автобус", "truck": "Грузовик", "van": "Фургон"}
VEHICLE_STATUS_LABELS = {
    "available": "Свободен",
    "on_trip": "В рейсе",
    "maintenance": "На обслуживании",
}
DRIVER_STATUS_LABELS = {
    "available": "Свободен",
    "on_trip": "В рейсе",
    "vacation": "Отпуск",
}
DECISION_LABELS = {"approved": "Согласовано", "rejected": "Отклонено"}
ROLE_LABELS = {"dispatcher": "Диспетчер", "head": "Руководитель"}

MONTHS_RU = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]


def format_date(value, fmt: str = "%d.%m.%Y") -> str:
    """Приводит дату из БД или datetime к строке для интерфейса."""
    if value is None or value == "":
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime(fmt)
    text = str(value).strip()
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).strftime(fmt)
        except ValueError:
            continue
    return text


def format_datetime(value) -> str:
    return format_date(value, "%d.%m.%Y %H:%M")


def parse_date(text: str) -> date:
    """Разбирает дату ISO. Хранение и ввод дат выполняются в формате ГГГГ-ММ-ДД."""
    text = (text or "").strip()
    try:
        value = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Дата должна быть указана в формате ГГГГ-ММ-ДД.") from exc
    if value.isoformat() != text:
        raise ValueError("Дата должна быть указана в формате ГГГГ-ММ-ДД.")
    return value


def parse_time(text: str):
    text = (text or "").strip()
    try:
        return datetime.strptime(text, "%H:%M").time()
    except ValueError as exc:
        raise ValueError("Время должно быть указано в формате ЧЧ:ММ.") from exc


def parse_datetime(text: str) -> datetime:
    """Разбирает дату и время ISO в формате ГГГГ-ММ-ДД ЧЧ:ММ."""
    text = (text or "").strip()
    try:
        value = datetime.strptime(text, "%Y-%m-%d %H:%M")
    except ValueError as exc:
        raise ValueError("Дата и время должны быть в формате ГГГГ-ММ-ДД ЧЧ:ММ.") from exc
    if value.strftime("%Y-%m-%d %H:%M") != text:
        raise ValueError("Дата и время должны быть в формате ГГГГ-ММ-ДД ЧЧ:ММ.")
    return value


def today_ru() -> str:
    now = datetime.now()
    return f"Сегодня: {now.day} {MONTHS_RU[now.month - 1]} {now.year}"
