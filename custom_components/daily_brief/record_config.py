"""Validate ordered UI records and preserve existing local storage format."""
from datetime import date
import re
from uuid import uuid4
from .const import MODULES
from .dates import normalize_date, origin

def record_view(kind, record):
    """Expose only fields supported by the native object selector."""
    common = {"name": record["name"], "enabled": record.get("enabled", True)}
    if kind == "growth":
        return {**common, "date": record["date"], "age": record.get("age", True),
                "days": record.get("days", False), "weeks": record.get("weeks", False)}
    calendar = record.get("calendar", "solar")
    value = (f"{int(record['year']):04d}-{int(record['month']):02d}-{int(record['day']):02d}"
             if calendar == "lunar" else record["date"])
    common.update(calendar=calendar, date=value, leap=record.get("leap", False) if calendar == "lunar" else False,
                  remind_days=record.get("remind_days", 30 if kind == "birthdays" else 365))
    if kind == "birthdays":
        common["show_age"] = record.get("show_age", False)
    else:
        common["mode"] = record.get("mode", "elapsed")
    return common

def _flag(record, key, default):
    value = record.get(key, default)
    if not isinstance(value, bool):
        raise ValueError("Invalid boolean")
    return value

def _integer(value, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value or not minimum <= value <= maximum:
        raise ValueError("Invalid number")
    return int(value)

def normalize_record(kind, value, today):
    if not isinstance(value, dict):
        raise ValueError("Invalid record")
    name = value.get("name", "").strip()
    if not name or len(name) > 80 or any(c in name for c in "\r\n"):
        raise ValueError("Invalid name")
    record = {"name": name, "enabled": _flag(value, "enabled", True)}
    calendar = "solar" if kind == "growth" else value.get("calendar", "solar")
    if calendar not in ("solar", "lunar"):
        raise ValueError("Invalid calendar")
    text = value["date"].strip()
    if calendar == "lunar":
        match = re.fullmatch(r"(\d{4})([-/])(\d{1,2})\2(\d{1,2})", text)
        if not match:
            raise ValueError("Invalid lunar date")
        year, month, day = int(match[1]), int(match[3]), int(match[4])
        if not (1900 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 30):
            raise ValueError("Invalid lunar date")
        record.update(calendar="lunar", year=year, month=month, day=day, leap=_flag(value, "leap", False))
    else:
        record["date"] = normalize_date(text)
        if kind != "growth":
            record["calendar"] = "solar"
    start = origin(record)
    if kind in ("growth", "birthdays") and start > today:
        raise ValueError("Future date")
    if kind == "growth":
        for key, default in (("age", True), ("days", False), ("weeks", False)):
            record[key] = _flag(value, key, default)
    else:
        record["remind_days"] = _integer(value.get("remind_days", 30 if kind == "birthdays" else 365), 0, 365)
        if kind == "birthdays":
            record["show_age"] = _flag(value, "show_age", False)
        else:
            mode = value.get("mode", "elapsed")
            if mode not in ("elapsed", "countdown", "both", "anniversary"):
                raise ValueError("Invalid display mode")
            record["mode"] = mode
    return record

class RecordValidationError(ValueError):
    def __init__(self, index):
        super().__init__("Invalid record")
        self.index = index

def normalize_records(kind, values, previous, today):
    if not isinstance(values, list):
        raise RecordValidationError(1)
    result = []
    unused = list(previous)
    for index, value in enumerate(values, 1):
        try:
            record = normalize_record(kind, value, today)
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            raise RecordValidationError(index) from None
        # Keep identities for unchanged/moved records; IDs are internal only.
        view = record_view(kind, record)
        match = next((old for old in unused if record_view(kind, old) == view), None)
        if match is None:
            # Preserve identity for a uniquely identifiable edited record.
            candidates = [old for old in unused if old.get("name") == record["name"]]
            match = candidates[0] if len(candidates) == 1 else None
        if match is not None:
            unused.remove(match)
        record["id"] = (match or {}).get("id") or uuid4().hex
        result.append(record)
    return result

def module_selection(cfg):
    """Current enabled modules in their actual message order."""
    return [{"module": k} for k in cfg["modules"] if k in MODULES]

def normalize_modules(values, old_order):
    if not isinstance(values, list) or any(not isinstance(item, dict) for item in values):
        raise ValueError("Invalid modules")
    selected = [item.get("module") for item in values]
    if any(not isinstance(k, str) or k not in MODULES for k in selected) or len(set(selected)) != len(selected):
        raise ValueError("Duplicate or unknown module")
    order = list(selected)
    for k in [*old_order, *MODULES]:
        if k in MODULES and k not in order:
            order.append(k)
    return {"modules": selected, "module_order": order}
