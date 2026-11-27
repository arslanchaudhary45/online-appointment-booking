#!/usr/bin/env python3
"""Online Appointment Booking — Book available appointments and receive confirmations.

Architecture
------------
This module is the **service layer**: pure functions that own the data
and the rules. They raise :class:`AppointmentError` on bad input or a missing
record instead of printing or exiting, so the command-line app and the
Flask web app (``app.py``) can both use them.

Records are stored in ``appointments.json`` next to this file. Standard library
only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "appointments.json")

# Field specs drive validation, the CLI and the web forms.
# kind: str | text | int | float | date | choice | bool | email | url
FIELDS = [{'name': 'customer', 'label': 'Customer', 'kind': 'str', 'required': True}, {'name': 'email', 'label': 'Email', 'kind': 'email', 'required': True}, {'name': 'phone', 'label': 'Phone', 'kind': 'str', 'required': False}, {'name': 'service', 'label': 'Service', 'kind': 'choice', 'required': True, 'choices': ['Consultation', 'Haircut', 'Dental Checkup', 'Car Service', 'Tutoring Session', 'Spa Treatment']}, {'name': 'date', 'label': 'Date', 'kind': 'date', 'required': True}, {'name': 'time', 'label': 'Time', 'kind': 'choice', 'required': True, 'choices': ['09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00', '16:00', '17:00']}, {'name': 'status', 'label': 'Status', 'kind': 'choice', 'required': True, 'choices': ['booked', 'confirmed', 'completed', 'cancelled'], 'default': 'booked'}, {'name': 'notes', 'label': 'Notes', 'kind': 'text', 'required': False}]
STATUS_FIELD = 'status'
STATUSES = ['booked', 'confirmed', 'completed', 'cancelled']


class AppointmentError(ValueError):
    """Raised when an operation is invalid (bad input, missing record)."""


def load_all() -> list[dict]:
    """Load all records from :data:`DATA_FILE` (empty list if missing)."""
    if not os.path.exists(DATA_FILE):
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            print(f"Warning: {DATA_FILE} is corrupted; starting with an "
                  "empty list.", file=sys.stderr)
            return []
    return data if isinstance(data, list) else []


def save_all(records: list[dict]) -> None:
    """Persist ``records`` to :data:`DATA_FILE` as indented JSON."""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)


def next_id(records: list[dict]) -> int:
    """Return the next free id for ``records``."""
    return max((r["id"] for r in records), default=0) + 1


def find(records: list[dict], record_id: int) -> dict | None:
    """Return the record with ``record_id``, or ``None``."""
    for record in records:
        if record["id"] == record_id:
            return record
    return None


def field_spec(name: str) -> dict | None:
    """Return the field spec for ``name``, or ``None``."""
    for spec in FIELDS:
        if spec["name"] == name:
            return spec
    return None


def clean_value(spec: dict, raw, partial: bool = False):
    """Validate and normalise one raw value against ``spec``.

    Returns the cleaned value, or ``None`` when the value is empty and
    the field is not required. Raises :class:`AppointmentError` on bad input.
    """
    name, kind = spec["name"], spec["kind"]
    label = spec.get("label", name)
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        if "default" in spec:
            return spec["default"]
        if spec.get("required") and not partial:
            raise AppointmentError(f"{label} is required.")
        return spec.get("default")
    if kind in ("str", "text"):
        value = str(raw).strip()
        if spec.get("required") and not value:
            raise AppointmentError(f"{label} is required.")
        return value
    if kind == "int":
        try:
            value = int(raw)
        except (TypeError, ValueError):
            raise AppointmentError(f"{label} must be a whole number, got {raw!r}.")
        if spec.get("min") is not None and value < spec["min"]:
            raise AppointmentError(f"{label} must be at least {spec['min']}.")
        return value
    if kind == "float":
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise AppointmentError(f"{label} must be a number, got {raw!r}.")
        if spec.get("min") is not None and value < spec["min"]:
            raise AppointmentError(f"{label} must be at least {spec['min']}.")
        return round(value, 2)
    if kind == "date":
        try:
            return datetime.strptime(str(raw).strip(), "%Y-%m-%d").date().isoformat()
        except ValueError:
            raise AppointmentError(f"{label} must be a date as YYYY-MM-DD, got {raw!r}.")
    if kind == "choice":
        value = str(raw).strip()
        if value not in spec["choices"]:
            raise AppointmentError(f"{label} must be one of "
                          f"{', '.join(spec['choices'])}, got {value!r}.")
        return value
    if kind == "bool":
        if isinstance(raw, bool):
            return raw
        return str(raw).lower() in ("1", "true", "yes", "on")
    if kind == "email":
        value = str(raw).strip()
        if "@" not in value or "." not in value.split("@")[-1]:
            raise AppointmentError(f"{label} must be a valid email address, got {value!r}.")
        return value
    if kind == "url":
        value = str(raw).strip()
        if not value.startswith(("http://", "https://")):
            raise AppointmentError(f"{label} must start with http:// or https://, "
                          f"got {value!r}.")
        return value
    return raw


def validate(data: dict, partial: bool = False) -> dict:
    """Validate ``data`` against :data:`FIELDS` and return cleaned values.

    Unknown keys are ignored. With ``partial=True`` only the keys
    present are validated (for edits).
    """
    cleaned = {}
    for spec in FIELDS:
        if spec["name"] in data:
            cleaned[spec["name"]] = clean_value(spec, data[spec["name"]],
                                                partial=partial)
        elif not partial:
            cleaned[spec["name"]] = clean_value(spec, None)
    return cleaned


def _record_defaults(record: dict, records: list[dict]) -> dict:
    """Extra defaults applied to a new record (overridden by extras)."""
    return {}


def add_record(data: dict) -> dict:
    """Validate ``data``, create a record, persist it and return it."""
    cleaned = validate(data)
    records = load_all()
    record = {"id": next_id(records), **cleaned,
              "created": date.today().isoformat()}
    record.update(_record_defaults(record, records))
    records.append(record)
    save_all(records)
    return record


def list_records(search: str = "", status: str = "", **filters) -> list[dict]:
    """Return records filtered by search text, status and field filters.

    ``search`` matches any string field case-insensitively; ``status``
    filters on :data:`STATUS_FIELD`; extra ``filters`` match exact
    field values (empty values are ignored).
    """
    records = load_all()
    if STATUS_FIELD and status:
        if status not in STATUSES:
            raise AppointmentError(f"Invalid status {status!r}: expected one of "
                          f"{', '.join(STATUSES)}.")
        records = [r for r in records if r.get(STATUS_FIELD) == status]
    for key, value in filters.items():
        if value in (None, ""):
            continue
        if key.startswith("min_"):
            field = key[4:]
            records = [r for r in records
                       if (r.get(field) is not None
                           and float(r.get(field)) >= float(value))]
        elif key.startswith("max_"):
            field = key[4:]
            records = [r for r in records
                       if (r.get(field) is not None
                           and float(r.get(field)) <= float(value))]
        else:
            records = [r for r in records if str(r.get(key, "")) == str(value)]
    if search:
        needle = search.strip().lower()
        def matches(record):
            for spec in FIELDS:
                if spec["kind"] in ("str", "text", "choice", "email", "url"):
                    if needle in str(record.get(spec["name"], "")).lower():
                        return True
            return False
        records = [r for r in records if matches(r)]
    return records


def update_record(record_id: int, data: dict) -> dict:
    """Update a record with the validated fields in ``data``."""
    records = load_all()
    record = find(records, record_id)
    if record is None:
        raise AppointmentError(f"No record with id {record_id}.")
    cleaned = validate(data, partial=True)
    changed = [k for k, v in cleaned.items() if v is not None]
    if not changed:
        raise AppointmentError("Nothing to change — pass at least one field to update.")
    for key in changed:
        record[key] = cleaned[key]
    save_all(records)
    return record


def delete_record(record_id: int) -> dict:
    """Delete a record and return it."""
    records = load_all()
    record = find(records, record_id)
    if record is None:
        raise AppointmentError(f"No record with id {record_id}.")
    records.remove(record)
    save_all(records)
    return record


def get_record(record_id: int) -> dict:
    """Return one record or raise :class:`AppointmentError` when missing."""
    record = find(load_all(), record_id)
    if record is None:
        raise AppointmentError(f"No record with id {record_id}.")
    return record


def stats() -> dict:
    """Return ``{"total", ...}`` counts, including one per status."""
    records = load_all()
    result: dict = {"total": len(records)}
    if STATUS_FIELD:
        for status in STATUSES:
            result[status] = sum(1 for r in records
                                 if r.get(STATUS_FIELD) == status)
    return result


def format_record(record: dict) -> str:
    """Render one record as a multi-line string for the command line."""
    lines = [f"[{record['id']}]"]
    for spec in FIELDS:
        value = record.get(spec["name"], "-")
        if isinstance(value, list):
            value = f"{len(value)} item(s)"
        lines.append(f"    {spec.get('label', spec['name'])}: {value}")
    return "\n".join(lines)



import secrets

TIME_SLOTS = ["09:00", "10:00", "11:00", "12:00", "13:00", "14:00",
              "15:00", "16:00", "17:00"]


def _record_defaults(record: dict, records: list[dict]) -> dict:
    """Give the booking a confirmation code and reject double-booking."""
    clash = any(r.get("service") == record.get("service")
                and r.get("date") == record.get("date")
                and r.get("time") == record.get("time")
                and r.get("status") != "cancelled"
                for r in records)
    if clash:
        raise AppointmentError(
            f"{record.get('service')} is already booked on "
            f"{record.get('date')} at {record.get('time')}. "
            "Pick another time.")
    record["code"] = "APT-" + secrets.token_hex(3).upper()
    return {}


def available_slots(service: str, day: str) -> list[str]:
    """Return the free time slots for ``service`` on ``day`` (YYYY-MM-DD)."""
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        raise AppointmentError(f"Invalid date {day!r}: expected YYYY-MM-DD.")
    if service not in [f["choices"] for f in FIELDS
                       if f["name"] == "service"][0]:
        raise AppointmentError(f"Unknown service {service!r}.")
    taken = {r["time"] for r in load_all()
             if r.get("service") == service and r.get("date") == day
             and r.get("status") != "cancelled"}
    return [slot for slot in TIME_SLOTS if slot not in taken]


def set_status(record_id: int, status: str) -> dict:
    """Change a booking's status and return it."""
    if status not in STATUSES:
        raise AppointmentError(f"Invalid status {status!r}.")
    record = get_record(record_id)
    records = load_all()
    target = find(records, record_id)
    target["status"] = status
    save_all(records)
    return target


def upcoming(today: date | None = None) -> list[dict]:
    """Return active bookings from ``today`` onwards, soonest first."""
    today = today or date.today()
    rows = [r for r in load_all()
            if r.get("status") in ("booked", "confirmed")
            and r.get("date")
            and datetime.strptime(r["date"], "%Y-%m-%d").date() >= today]
    rows.sort(key=lambda r: (r["date"], r["time"]))
    return rows


def index_extra() -> dict:
    """Extra context: upcoming bookings and their count."""
    rows = upcoming()
    return {"upcoming": rows, "upcoming_count": len(rows)}



# ---------------------------------------------------------------------------
# Command-line wrappers
# ---------------------------------------------------------------------------

def cmd_add(args: argparse.Namespace) -> int:
    """Add a record from parsed CLI arguments."""
    try:
        data = {spec["name"]: getattr(args, spec["name"], None)
                for spec in FIELDS}
        record = add_record(data)
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Added [{record['id']}].")
    print(format_record(record))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """List records from parsed CLI arguments."""
    try:
        kwargs = {}
        if STATUS_FIELD:
            kwargs["status"] = args.status or ""
        for spec in FIELDS:
            if spec["kind"] == "choice" and spec["name"] != STATUS_FIELD:
                value = getattr(args, spec["name"], None)
                if value:
                    kwargs[spec["name"]] = value
        records = list_records(search=args.search or "", **kwargs)
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not records:
        print("No records found.")
        return 0
    for record in records:
        print(format_record(record))
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    """Show one record from parsed CLI arguments."""
    try:
        record = get_record(args.id)
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(format_record(record))
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    """Edit a record from parsed CLI arguments."""
    data = {spec["name"]: getattr(args, spec["name"], None)
            for spec in FIELDS
            if getattr(args, spec["name"], None) is not None}
    try:
        record = update_record(args.id, data)
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Updated [{record['id']}].")
    print(format_record(record))
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    """Delete a record from parsed CLI arguments."""
    try:
        record = delete_record(args.id)
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Deleted [{record['id']}].")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """Print record statistics."""
    result = stats()
    for key, value in result.items():
        print(f"{key}: {value}")
    return 0



def cmd_slots(args: argparse.Namespace) -> int:
    """List free slots from parsed CLI arguments."""
    try:
        free = available_slots(args.service, args.date)
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not free:
        print(f"No free slots for {args.service} on {args.date}.")
        return 0
    print(f"Free slots for {args.service} on {args.date}: "
          + ", ".join(free))
    return 0


def cmd_confirm(args: argparse.Namespace) -> int:
    """Confirm a booking from parsed CLI arguments."""
    try:
        record = set_status(args.id, "confirmed")
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Confirmed booking [{record['id']}] ({record['code']}).")
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    """Cancel a booking from parsed CLI arguments."""
    try:
        record = set_status(args.id, "cancelled")
    except AppointmentError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Cancelled booking [{record['id']}] ({record['code']}).")
    return 0



def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="appointments.py", description="Online Appointment Booking — Book available appointments and receive confirmations.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a new record.")
    for spec in FIELDS:
        kwargs: dict = {"help": spec.get("label", spec["name"])}
        if spec["kind"] == "choice":
            kwargs["choices"] = spec["choices"]
        if not spec.get("required"):
            kwargs["default"] = None
        if spec["kind"] == "bool":
            kwargs["action"] = "store_true"
            kwargs.pop("default", None)
            kwargs["default"] = None
        p_add.add_argument(f"--{spec['name'].replace('_', '-')}", **kwargs)
    p_add.set_defaults(func=cmd_add)

    p_list = sub.add_parser("list", help="List records.")
    p_list.add_argument("--search", default="", help="Search text.")
    if STATUS_FIELD:
        p_list.add_argument("--status", choices=STATUSES, default=None,
                            help="Filter by status.")
    for spec in FIELDS:
        if spec["kind"] == "choice" and spec["name"] != STATUS_FIELD:
            p_list.add_argument(f"--{spec['name'].replace('_', '-')}",
                                choices=spec["choices"], default=None,
                                help=f"Filter by {spec.get('label', spec['name'])}.")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one record.")
    p_show.add_argument("id", type=int, help="Record id.")
    p_show.set_defaults(func=cmd_show)

    p_edit = sub.add_parser("edit", help="Edit a record.")
    p_edit.add_argument("id", type=int, help="Record id.")
    for spec in FIELDS:
        kwargs = {"help": f"New {spec.get('label', spec['name'])}.",
                  "default": None}
        if spec["kind"] == "choice":
            kwargs["choices"] = spec["choices"]
        if spec["kind"] == "bool":
            kwargs["action"] = "store_true"
        p_edit.add_argument(f"--{spec['name'].replace('_', '-')}", **kwargs)
    p_edit.set_defaults(func=cmd_edit)

    p_delete = sub.add_parser("delete", help="Delete a record.")
    p_delete.add_argument("id", type=int, help="Record id.")
    p_delete.set_defaults(func=cmd_delete)

    p_stats = sub.add_parser("stats", help="Show statistics.")
    p_stats.set_defaults(func=cmd_stats)

    
    p_slots = sub.add_parser("slots", help="List free time slots.")
    p_slots.add_argument("--service", required=True,
                         help="Service name.")
    p_slots.add_argument("--date", required=True,
                         help="Date as YYYY-MM-DD.")
    p_slots.set_defaults(func=cmd_slots)

    p_conf = sub.add_parser("confirm", help="Confirm a booking.")
    p_conf.add_argument("id", type=int, help="Booking id.")
    p_conf.set_defaults(func=cmd_confirm)

    p_can = sub.add_parser("cancel", help="Cancel a booking.")
    p_can.add_argument("id", type=int, help="Booking id.")
    p_can.set_defaults(func=cmd_cancel)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for the command-line app."""
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
