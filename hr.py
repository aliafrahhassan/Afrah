#!/usr/bin/env python3
"""HR Dashboard — a simple CLI for HR employee management."""

import argparse
import json
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

EMPLOYEES_FILE = Path(__file__).parent / "employees.json"
STATUSES = ("active", "on_leave", "terminated")
STATUS_SYMBOL = {"active": "●", "on_leave": "◐", "terminated": "○"}


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------

def load_employees() -> list[dict]:
    if not EMPLOYEES_FILE.exists():
        return []
    with EMPLOYEES_FILE.open() as f:
        return json.load(f)


def save_employees(employees: list[dict]) -> None:
    with EMPLOYEES_FILE.open("w") as f:
        json.dump(employees, f, indent=2)


def next_id(employees: list[dict]) -> int:
    return max((e["id"] for e in employees), default=0) + 1


def find_employee(employees: list[dict], emp_id: int) -> dict | None:
    for e in employees:
        if e["id"] == emp_id:
            return e
    return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def tenure_years(hire_date: str, today: date | None = None) -> float:
    today = today or date.today()
    hd = date.fromisoformat(hire_date)
    return round((today - hd).days / 365.25, 1)


def format_salary(salary: float) -> str:
    return f"${salary:,.0f}"


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_add(args: argparse.Namespace) -> None:
    employees = load_employees()
    hire_date = args.hire_date or date.today().isoformat()
    try:
        date.fromisoformat(hire_date)
    except ValueError:
        print(f"Invalid hire date '{hire_date}' (expected YYYY-MM-DD).", file=sys.stderr)
        sys.exit(1)

    employee = {
        "id": next_id(employees),
        "name": args.name,
        "department": args.department,
        "position": args.position,
        "salary": args.salary,
        "hire_date": hire_date,
        "status": "active",
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    employees.append(employee)
    save_employees(employees)
    print(f"Added #{employee['id']}: {employee['name']} — {employee['position']} ({employee['department']})")


def cmd_list(args: argparse.Namespace) -> None:
    employees = load_employees()

    if args.department:
        employees = [e for e in employees if e["department"].lower() == args.department.lower()]
    if args.status:
        employees = [e for e in employees if e["status"] == args.status]

    if not employees:
        print("No employees found.")
        return

    employees.sort(key=lambda e: (e["department"].lower(), e["name"].lower()))

    col_id = max(len(str(e["id"])) for e in employees)
    col_name = max(len(e["name"]) for e in employees)
    col_dept = max(len(e["department"]) for e in employees)
    col_pos = max(len(e["position"]) for e in employees)

    print()
    for e in employees:
        sym = STATUS_SYMBOL[e["status"]]
        id_str = str(e["id"]).rjust(col_id)
        name = e["name"].ljust(col_name)
        dept = e["department"].ljust(col_dept)
        pos = e["position"].ljust(col_pos)
        salary = format_salary(e["salary"]).rjust(10)
        print(f"  {sym} #{id_str}  {name}  {dept}  {pos}  {salary}")
    print()


def cmd_remove(args: argparse.Namespace) -> None:
    employees = load_employees()
    target = find_employee(employees, args.id)
    if target is None:
        print(f"Employee #{args.id} not found.", file=sys.stderr)
        sys.exit(1)
    employees = [e for e in employees if e["id"] != args.id]
    save_employees(employees)
    print(f"Removed #{args.id}: {target['name']}")


def cmd_status(args: argparse.Namespace) -> None:
    employees = load_employees()
    employee = find_employee(employees, args.id)
    if employee is None:
        print(f"Employee #{args.id} not found.", file=sys.stderr)
        sys.exit(1)
    previous = employee["status"]
    employee["status"] = args.new_status
    if args.new_status == "terminated":
        employee["terminated_at"] = datetime.now().isoformat(timespec="seconds")
    save_employees(employees)
    print(f"#{args.id} {employee['name']}: {previous} → {args.new_status}")


def cmd_dashboard(args: argparse.Namespace) -> None:
    employees = load_employees()

    total = len(employees)
    if total == 0:
        print("\n  HR DASHBOARD")
        print("  " + "─" * 38)
        print("  No employees on record.\n")
        return

    status_counts = Counter(e["status"] for e in employees)
    dept_counts = Counter(e["department"] for e in employees)
    active = [e for e in employees if e["status"] == "active"]

    total_payroll = sum(e["salary"] for e in active)
    avg_salary = total_payroll / len(active) if active else 0
    avg_tenure = (
        sum(tenure_years(e["hire_date"]) for e in active) / len(active) if active else 0
    )

    print()
    print("  HR DASHBOARD")
    print("  " + "─" * 38)
    print(f"  Headcount              {total}")
    print(f"    ● active             {status_counts.get('active', 0)}")
    print(f"    ◐ on leave           {status_counts.get('on_leave', 0)}")
    print(f"    ○ terminated         {status_counts.get('terminated', 0)}")
    print()
    print(f"  Active payroll         {format_salary(total_payroll)}")
    print(f"  Average salary         {format_salary(avg_salary)}")
    print(f"  Average tenure         {avg_tenure:.1f} yrs")
    print()
    print("  By department")
    width = max(len(d) for d in dept_counts) if dept_counts else 0
    for dept, count in sorted(dept_counts.items(), key=lambda x: (-x[1], x[0].lower())):
        bar = "█" * count
        print(f"    {dept.ljust(width)}  {str(count).rjust(3)}  {bar}")
    print()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hr",
        description="HR Dashboard — simple CLI for HR management",
    )
    sub = parser.add_subparsers(dest="command", metavar="command")
    sub.required = True

    # add
    p_add = sub.add_parser("add", help="Add a new employee")
    p_add.add_argument("name", help="Employee name")
    p_add.add_argument("--department", "-d", required=True, help="Department")
    p_add.add_argument("--position", "-p", required=True, help="Job title")
    p_add.add_argument("--salary", "-s", type=float, required=True, help="Annual salary")
    p_add.add_argument("--hire-date", dest="hire_date", default=None,
                       help="Hire date YYYY-MM-DD (default: today)")
    p_add.set_defaults(func=cmd_add)

    # list
    p_list = sub.add_parser("list", help="List employees")
    p_list.add_argument("--department", "-d", default=None, help="Filter by department")
    p_list.add_argument("--status", choices=STATUSES, default=None, help="Filter by status")
    p_list.set_defaults(func=cmd_list)

    # remove
    p_remove = sub.add_parser("remove", help="Remove an employee record")
    p_remove.add_argument("id", type=int, help="Employee ID")
    p_remove.set_defaults(func=cmd_remove)

    # status
    p_status = sub.add_parser("status", help="Change an employee's status")
    p_status.add_argument("id", type=int, help="Employee ID")
    p_status.add_argument("new_status", choices=STATUSES, help="New status")
    p_status.set_defaults(func=cmd_status)

    # dashboard
    p_dash = sub.add_parser("dashboard", help="Show HR dashboard summary")
    p_dash.set_defaults(func=cmd_dashboard)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
