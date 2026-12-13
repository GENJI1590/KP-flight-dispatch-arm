"""Пересоздание демонстрационной базы данных."""
from database.db_manager import DatabaseManager


def main():
    db = DatabaseManager()
    db.reset_db()
    summary = db.connect().execute(
        """SELECT (SELECT COUNT(*) FROM users), (SELECT COUNT(*) FROM requests),
                  (SELECT COUNT(*) FROM approvals), (SELECT COUNT(*) FROM trips)"""
    ).fetchone()
    db.close()
    print("База данных создана заново.")
    print(f"Пользователей: {summary[0]}, заявок: {summary[1]}, "
          f"решений: {summary[2]}, рейсов: {summary[3]}.")


if __name__ == "__main__":
    main()
