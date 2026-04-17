"""Tests for hr.py"""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TMP_DIR = tempfile.mkdtemp()
TMP_FILE = Path(TMP_DIR) / "employees.json"

import hr as _hr_module
_hr_module.EMPLOYEES_FILE = TMP_FILE
import hr


def _reset():
    TMP_FILE.unlink(missing_ok=True)


def _run(*argv):
    parser = hr.build_parser()
    args = parser.parse_args(list(argv))
    args.func(args)


def _capture(*argv):
    with patch("sys.stdout", new_callable=io.StringIO) as out:
        _run(*argv)
        return out.getvalue()


class TestStorage(unittest.TestCase):
    def setUp(self):
        _reset()

    def test_load_empty(self):
        self.assertEqual(hr.load_employees(), [])

    def test_save_and_load(self):
        records = [{"id": 1, "name": "Alice"}]
        hr.save_employees(records)
        self.assertEqual(hr.load_employees(), records)

    def test_next_id_empty(self):
        self.assertEqual(hr.next_id([]), 1)

    def test_next_id_non_empty(self):
        self.assertEqual(hr.next_id([{"id": 2}, {"id": 5}]), 6)

    def test_find_employee(self):
        records = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]
        self.assertEqual(hr.find_employee(records, 2)["name"], "Bob")
        self.assertIsNone(hr.find_employee(records, 99))


class TestAdd(unittest.TestCase):
    def setUp(self):
        _reset()

    def test_add_creates_employee(self):
        _run("add", "Alice", "-d", "Engineering", "-p", "Dev", "-s", "90000")
        employees = hr.load_employees()
        self.assertEqual(len(employees), 1)
        self.assertEqual(employees[0]["name"], "Alice")
        self.assertEqual(employees[0]["department"], "Engineering")
        self.assertEqual(employees[0]["position"], "Dev")
        self.assertEqual(employees[0]["salary"], 90000)
        self.assertEqual(employees[0]["status"], "active")

    def test_add_increments_id(self):
        _run("add", "Alice", "-d", "Eng", "-p", "Dev", "-s", "1")
        _run("add", "Bob", "-d", "Eng", "-p", "Dev", "-s", "1")
        employees = hr.load_employees()
        self.assertEqual(employees[0]["id"], 1)
        self.assertEqual(employees[1]["id"], 2)

    def test_add_invalid_hire_date(self):
        with self.assertRaises(SystemExit):
            _run("add", "Alice", "-d", "Eng", "-p", "Dev", "-s", "1",
                 "--hire-date", "not-a-date")


class TestRemove(unittest.TestCase):
    def setUp(self):
        _reset()
        hr.save_employees([
            {"id": 1, "name": "Alice", "department": "Eng", "position": "Dev",
             "salary": 1, "hire_date": "2024-01-01", "status": "active"},
            {"id": 2, "name": "Bob", "department": "Eng", "position": "Dev",
             "salary": 1, "hire_date": "2024-01-01", "status": "active"},
        ])

    def test_remove_removes(self):
        _run("remove", "1")
        employees = hr.load_employees()
        self.assertEqual(len(employees), 1)
        self.assertEqual(employees[0]["id"], 2)

    def test_remove_missing(self):
        with self.assertRaises(SystemExit):
            _run("remove", "99")


class TestStatus(unittest.TestCase):
    def setUp(self):
        _reset()
        hr.save_employees([
            {"id": 1, "name": "Alice", "department": "Eng", "position": "Dev",
             "salary": 1, "hire_date": "2024-01-01", "status": "active"},
        ])

    def test_status_change(self):
        _run("status", "1", "on_leave")
        self.assertEqual(hr.load_employees()[0]["status"], "on_leave")

    def test_status_terminated_stamps_date(self):
        _run("status", "1", "terminated")
        employee = hr.load_employees()[0]
        self.assertEqual(employee["status"], "terminated")
        self.assertIn("terminated_at", employee)

    def test_status_missing(self):
        with self.assertRaises(SystemExit):
            _run("status", "99", "active")


class TestList(unittest.TestCase):
    def setUp(self):
        _reset()
        hr.save_employees([
            {"id": 1, "name": "Alice", "department": "Engineering", "position": "Dev",
             "salary": 100000, "hire_date": "2024-01-01", "status": "active"},
            {"id": 2, "name": "Bob", "department": "Sales", "position": "Rep",
             "salary": 60000, "hire_date": "2024-01-01", "status": "on_leave"},
            {"id": 3, "name": "Carol", "department": "Engineering", "position": "Lead",
             "salary": 120000, "hire_date": "2024-01-01", "status": "active"},
        ])

    def test_list_all(self):
        output = _capture("list")
        self.assertIn("Alice", output)
        self.assertIn("Bob", output)
        self.assertIn("Carol", output)

    def test_filter_by_department(self):
        output = _capture("list", "-d", "Engineering")
        self.assertIn("Alice", output)
        self.assertIn("Carol", output)
        self.assertNotIn("Bob", output)

    def test_filter_by_status(self):
        output = _capture("list", "--status", "on_leave")
        self.assertIn("Bob", output)
        self.assertNotIn("Alice", output)

    def test_filter_empty(self):
        output = _capture("list", "-d", "Nowhere")
        self.assertIn("No employees found", output)


class TestDashboard(unittest.TestCase):
    def setUp(self):
        _reset()

    def test_dashboard_empty(self):
        output = _capture("dashboard")
        self.assertIn("HR DASHBOARD", output)
        self.assertIn("No employees", output)

    def test_dashboard_summary(self):
        hr.save_employees([
            {"id": 1, "name": "Alice", "department": "Engineering", "position": "Dev",
             "salary": 100000, "hire_date": "2024-01-01", "status": "active"},
            {"id": 2, "name": "Bob", "department": "Sales", "position": "Rep",
             "salary": 60000, "hire_date": "2024-01-01", "status": "on_leave"},
            {"id": 3, "name": "Carol", "department": "Engineering", "position": "Lead",
             "salary": 120000, "hire_date": "2024-01-01", "status": "active"},
        ])
        output = _capture("dashboard")
        self.assertIn("Headcount", output)
        self.assertIn("3", output)
        self.assertIn("Engineering", output)
        self.assertIn("Sales", output)
        # active payroll is 100000 + 120000 = 220000 (Bob is on_leave, excluded)
        self.assertIn("$220,000", output)


class TestHelpers(unittest.TestCase):
    def test_tenure_years(self):
        from datetime import date as _date
        result = hr.tenure_years("2024-04-17", today=_date(2026, 4, 17))
        self.assertAlmostEqual(result, 2.0, places=1)

    def test_format_salary(self):
        self.assertEqual(hr.format_salary(1234567), "$1,234,567")


if __name__ == "__main__":
    unittest.main()
