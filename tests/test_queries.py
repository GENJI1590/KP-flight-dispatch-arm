"""Проверка 12 обязательных SQL-запросов Q01-Q12."""
import shutil
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.db_manager import (  # noqa: E402
    Q05_FREE_VEHICLES,
    Q06_FREE_DRIVERS,
    DatabaseManager,
)


def main():
    temp_dir = Path(tempfile.mkdtemp(prefix="bts_queries_"))
    db = DatabaseManager(temp_dir / "queries.db")
    db.init_db()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    departure = f"{tomorrow} 08:00"
    arrival = f"{tomorrow} 12:00"
    checks = []

    rows = db.search_requests("", "")
    checks.append(("Q01", len(rows), rows[0]["request_number"] if rows else "-"))

    rows = db.get_requests_for_date(tomorrow)
    checks.append(("Q02", len(rows), rows[0]["request_number"] if rows else "-"))

    card = db.get_request_card(1)
    checks.append(("Q03", 1 if card else 0, card["request_number"] if card else "-"))

    rows = db.get_trips()
    checks.append(("Q04", len(rows), rows[0]["request_number"] if rows else "-"))

    rows = db.query_free_vehicles(departure, arrival)
    checks.append(("Q05", len(rows), rows[0]["plate_number"] if rows else "-"))

    rows = db.query_free_drivers(departure, arrival)
    checks.append(("Q06", len(rows), rows[0]["full_name"] if rows else "-"))

    rows = db.get_status_summary()
    checks.append(("Q07", len(rows), rows[0]["status"] if rows else "-"))

    rows = db.get_rejection_reasons()
    checks.append(("Q08", len(rows), rows[0]["name"] if rows else "-"))

    rows = db.get_driver_month_load(date.today().strftime("%Y-%m"))
    checks.append(("Q09", len(rows), rows[0]["full_name"] if rows else "-"))

    rows = db.get_customers_above_average()
    checks.append(("Q10", len(rows), rows[0]["name"] if rows else "-"))

    request_id = db.create_request(
        1, 1, (date.today() + timedelta(days=3)).isoformat(), "09:00",
        8, 0, "Проверка Q11", "normal", "Q11", 1)
    checks.append(("Q11", 1 if request_id else 0, f"id={request_id}"))

    in_progress = next(t for t in db.get_trips() if t["status"] == "in_progress")
    db.complete_trip(in_progress["id"])
    card = db.get_request_card(in_progress["request_id"])
    checks.append(("Q12", 1 if card["status"] == "completed" else 0,
                   card["request_number"]))

    failed = False
    for code, count, sample in checks:
        mark = "OK" if count > 0 else "ПУСТО"
        if count == 0:
            failed = True
        print(f"{code}: {mark}, строк: {count}, пример: {sample}")

    week_start = date.today() + timedelta(days=1)
    monday = week_start - timedelta(days=week_start.weekday())
    sunday = monday + timedelta(days=6)
    print("\nEXPLAIN QUERY PLAN Q05:")
    for line in db.explain_plan(Q05_FREE_VEHICLES, (arrival, departure)):
        print("  " + line)
    print("EXPLAIN QUERY PLAN Q06:")
    for line in db.explain_plan(Q06_FREE_DRIVERS,
                                (monday.isoformat(), sunday.isoformat(), arrival, departure)):
        print("  " + line)

    db.close()
    shutil.rmtree(temp_dir, ignore_errors=True)
    print(f"\nИТОГ: проверено {len(checks)} запросов, пустых: "
          f"{sum(1 for _, count, _ in checks if count == 0)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
