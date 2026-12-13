"""15 тестовых случаев курсового проекта (временная копия базы)."""
import shutil
import sys
import tempfile
import traceback
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.db_manager import BusinessError, DatabaseManager  # noqa: E402
from gui.export import export_to_excel  # noqa: E402

DESCRIPTIONS = {
    "test_01": "вход с верными данными",
    "test_02": "вход с неверным паролем",
    "test_03": "создание корректной заявки",
    "test_04": "отказ при дате в прошлом",
    "test_05": "согласование заявки со свободными ресурсами",
    "test_06": "отказ без причины недопустим",
    "test_07": "повторное согласование запрещено",
    "test_08": "транспорт с недостаточной вместимостью не проходит",
    "test_09": "занятый транспорт не проходит",
    "test_10": "занятый водитель не проходит",
    "test_11": "завершение рейса освобождает ресурсы",
    "test_12": "отчёт по статусам считает верно",
    "test_13": "отчёт по причинам отказов считает верно",
    "test_14": "экспорт в Excel создаёт файл",
    "test_15": "восстановление демо-базы",
}


class TestCases(unittest.TestCase):
    db = None
    temp_dir = None

    @classmethod
    def setUpClass(cls):
        cls.temp_dir = Path(tempfile.mkdtemp(prefix="bts_tests_"))
        cls.db = DatabaseManager(cls.temp_dir / "test.db")
        cls.db.init_db()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def setUp(self):
        self.db = type(self).db
        self.today = date.today()

    # ------------------------------------------------------------------ вход
    def test_01(self):
        user = self.db.authenticate("dispatcher", "12345")
        self.assertIsNotNone(user)
        self.assertEqual(user["role"], "dispatcher")

    def test_02(self):
        self.assertIsNone(self.db.authenticate("dispatcher", "wrong"))

    # -------------------------------------------------------------- заявки
    def test_03(self):
        cls = type(self)
        day = (self.today + timedelta(days=2)).isoformat()
        cls.request_id = self.db.create_request(
            1, 1, day, "09:00", 10, 0, "Тестовая группа", "normal", "Комментарий", 1)
        card = self.db.get_request_card(cls.request_id)
        self.assertEqual(card["status"], "new")
        self.assertTrue(card["request_number"].startswith("ЗР-"))

    def test_04(self):
        yesterday = (self.today - timedelta(days=1)).isoformat()
        with self.assertRaises(BusinessError):
            self.db.create_request(1, 1, yesterday, "09:00", 5, 0, "", "normal", "", 1)

    def test_05(self):
        cls = type(self)
        cls.departure_date = (self.today + timedelta(days=2)).isoformat()
        cardinal = self.db.get_request_card(cls.request_id)
        cls.departure = f"{cls.departure_date} 09:00"
        duration = cardinal["standard_duration_min"]
        vehicles = self.db.get_available_vehicles(cls.request_id, cls.departure, duration)
        drivers = self.db.get_available_drivers(cls.request_id, cls.departure, duration)
        vehicle = next(v for v in vehicles if v["suitable"])
        driver = next(d for d in drivers if d["suitable"])
        cls.vehicle_id = vehicle["id"]
        cls.driver_id = driver["id"]
        cls.trip_id = self.db.approve_request(
            cls.request_id, 1, cls.vehicle_id, cls.driver_id, cls.departure, 950)
        self.assertEqual(self.db.get_request_card(cls.request_id)["status"], "assigned")

    def test_06(self):
        day = (self.today + timedelta(days=5)).isoformat()
        request_id = self.db.create_request(2, 3, day, "10:00", 0, 4.0, "Груз", "normal", "", 1)
        with self.assertRaises(BusinessError):
            self.db.reject_request(request_id, 1, 1, "   ", "")
        self.assertEqual(self.db.get_request_card(request_id)["status"], "new")

    def test_07(self):
        cls = type(self)
        with self.assertRaises(BusinessError):
            self.db.approve_request(cls.request_id, 1, cls.vehicle_id, cls.driver_id,
                                    cls.departure, 950)

    def test_08(self):
        day = (self.today + timedelta(days=4)).isoformat()
        request_id = self.db.create_request(3, 1, day, "09:00", 40, 0, "Большая группа",
                                            "normal", "", 1)
        departure = f"{day} 09:00"
        duration = self.db.get_request_card(request_id)["standard_duration_min"]
        vehicles = self.db.get_available_vehicles(request_id, departure, duration)
        drivers = self.db.get_available_drivers(request_id, departure, duration)
        vehicle = next(v for v in vehicles if not v["busy"] and v["capacity"] < 40)
        driver = next(d for d in drivers if d["suitable"])
        with self.assertRaises(BusinessError) as context:
            self.db.approve_request(request_id, 1, vehicle["id"], driver["id"], departure, 500)
        self.assertIn("ПР-02", str(context.exception))

    def test_09(self):
        cls = type(self)
        request_id = self.db.create_request(4, 1, cls.departure_date, "09:00", 2, 0,
                                            "Проверка занятости", "normal", "", 1)
        drivers = self.db.get_available_drivers(
            request_id, cls.departure, self.db.get_request_card(request_id)["standard_duration_min"])
        driver = next(d for d in drivers if d["suitable"])
        with self.assertRaises(BusinessError) as context:
            self.db.approve_request(request_id, 1, cls.vehicle_id, driver["id"],
                                    cls.departure, 300)
        self.assertIn("ПР-03", str(context.exception))

    def test_10(self):
        cls = type(self)
        request_id = self.db.create_request(4, 1, cls.departure_date, "09:00", 2, 0,
                                            "Проверка водителя", "normal", "", 1)
        duration = self.db.get_request_card(request_id)["standard_duration_min"]
        vehicles = self.db.get_available_vehicles(request_id, cls.departure, duration)
        vehicle = next(v for v in vehicles if not v["busy"] and v["fits"])
        with self.assertRaises(BusinessError) as context:
            self.db.approve_request(request_id, 1, vehicle["id"], cls.driver_id,
                                    cls.departure, 300)
        self.assertIn("ПР-03", str(context.exception))

    def test_11(self):
        cls = type(self)
        self.db.start_trip(cls.trip_id)
        self.db.complete_trip(cls.trip_id)
        self.assertEqual(self.db.get_request_card(cls.request_id)["status"], "completed")
        trip = next(t for t in self.db.get_trips() if t["id"] == cls.trip_id)
        self.assertEqual(trip["status"], "completed")
        start = cls.departure
        end = f"{cls.departure_date} 13:00"
        free_vehicles = self.db.query_free_vehicles(start, end)
        free_drivers = self.db.query_free_drivers(start, end)
        self.assertTrue(any(v["id"] == cls.vehicle_id for v in free_vehicles))
        self.assertTrue(any(d["id"] == cls.driver_id for d in free_drivers))

    # -------------------------------------------------------------- отчёты
    def test_12(self):
        start = (self.today - timedelta(days=365)).isoformat()
        end = (self.today + timedelta(days=365)).isoformat()
        report = self.db.report_requests(start, end)
        values = dict(report["rows"])
        row = self.db.connect().execute(
            """SELECT COUNT(*) AS total,
                      SUM(CASE WHEN status IN ('assigned','completed') THEN 1 ELSE 0 END) AS approved,
                      SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected
               FROM requests WHERE requested_date BETWEEN ? AND ?""",
            (start, end)).fetchone()
        self.assertEqual(values["Всего заявок"], row["total"])
        self.assertEqual(values["Согласовано"], row["approved"])
        self.assertEqual(values["Отклонено"], row["rejected"])

    def test_13(self):
        start = (self.today - timedelta(days=365)).isoformat()
        end = (self.today + timedelta(days=365)).isoformat()
        report = self.db.report_rejections(start, end)
        expected = self.db.connect().execute(
            """SELECT COUNT(*) FROM approvals
               WHERE decision = 'rejected' AND date(decided_at) BETWEEN ? AND ?""",
            (start, end)).fetchone()[0]
        self.assertEqual(sum(row[1] for row in report["rows"]), expected)

    def test_14(self):
        start = (self.today - timedelta(days=365)).isoformat()
        end = (self.today + timedelta(days=365)).isoformat()
        report = self.db.report_requests(start, end)
        path = type(self).temp_dir / "report.xlsx"
        export_to_excel(path, report["title"], report["headers"], report["rows"],
                        f"Период: {start} - {end}")
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 0)
        from openpyxl import load_workbook
        workbook = load_workbook(path)
        self.assertEqual(workbook.active["A1"].value, "Сводка по заявкам за период")
        workbook.close()

    def test_15(self):
        self.db.reset_db()
        summary = self.db.connect().execute(
            """SELECT (SELECT COUNT(*) FROM users), (SELECT COUNT(*) FROM requests),
                      (SELECT COUNT(*) FROM trips), (SELECT COUNT(*) FROM approvals)"""
        ).fetchone()
        self.assertEqual(tuple(summary), (2, 29, 14, 20))
        number = self.db.connect().execute("SELECT request_number FROM requests WHERE id = 1").fetchone()[0]
        self.assertTrue(number.startswith("ЗР-"))


def main():
    TestCases.setUpClass()
    passed = 0
    total = 0
    for name in sorted(DESCRIPTIONS):
        total += 1
        case = TestCases(name)
        case.setUp()
        try:
            getattr(case, name)()
        except Exception:
            print(f"[ПРОВАЛЕН] TC-{name[5:7]}: {DESCRIPTIONS[name]}")
            traceback.print_exc()
        else:
            passed += 1
            print(f"[ПРОЙДЕН] TC-{name[5:7]}: {DESCRIPTIONS[name]}")
        finally:
            case.tearDown()
    TestCases.tearDownClass()
    print(f"\nИТОГ: Пройдено {passed} из {total} тестов")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
