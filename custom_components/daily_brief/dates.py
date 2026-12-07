"""Date calculations. No Home Assistant or network dependencies."""
from calendar import monthrange
from datetime import date
import re
from lunar_python import Lunar, Solar

def lunar_date(year, month, day, leap=False):
    """Convert an existing lunar date, raising ValueError for nonexistent dates."""
    try:
        value = Lunar.fromYmd(year, -month if leap else month, day).getSolar()
        result = date(value.getYear(), value.getMonth(), value.getDay())
        check = Solar.fromYmd(result.year, result.month, result.day).getLunar()
        if (check.getYear(), check.getMonth(), check.getDay()) != (year, -month if leap else month, day):
            raise ValueError("Invalid lunar date")
        return result
    except (ValueError, TypeError, IndexError, ArithmeticError) as exc:
        raise ValueError("Invalid lunar date") from exc
    except Exception as exc:
        raise ValueError("Invalid lunar date") from exc

def normalize_date(value):
    """Accept a directly typed calendar date and store an ISO date."""
    match = re.fullmatch(r"(\d{4})([-/])(\d{1,2})\2(\d{1,2})", value.strip())
    if not match:
        raise ValueError("Invalid date format")
    return date(int(match[1]), int(match[3]), int(match[4])).isoformat()

def origin(record):
    if record.get("calendar") == "lunar":
        return lunar_date(int(record["year"]), int(record["month"]), int(record["day"]), record.get("leap", False))
    return date.fromisoformat(record["date"])

def next_occurrence(record, today):
    start = origin(record)
    if start >= today:
        return start
    if record.get("calendar") == "lunar":
        year = Solar.fromYmd(today.year, today.month, today.day).getLunar().getYear()
        # A missing leap month or day 30 is skipped rather than silently changing the date.
        for y in range(year, year + 25):
            try:
                candidate = lunar_date(y, int(record["month"]), int(record["day"]), record.get("leap", False))
            except ValueError:
                continue
            if candidate >= today:
                return candidate
        return None
    for y in range(today.year, today.year + 9):
        try:
            candidate = date(y, start.month, start.day)
        except ValueError:
            continue
        if candidate >= today:
            return candidate
    return None

def age_parts(start, today):
    if today < start:
        raise ValueError("Future date")
    months = (today.year - start.year) * 12 + today.month - start.month
    def anchor(n):
        y, m = divmod(start.year * 12 + start.month - 1 + n, 12)
        return date(y, m + 1, min(start.day, monthrange(y, m + 1)[1]))
    if anchor(months) > today:
        months -= 1
    return months // 12, months % 12, (today - anchor(months)).days

def age_text(start, today):
    y, m, d = age_parts(start, today)
    return "".join(f"{v}{u}" for v, u in [(y, "岁"), (m, "个月"), (d, "天")] if v) or "0天"

def family_lines(kind, records, today):
    lines = []
    for r in records:
        if not r.get("enabled", True):
            continue
        start = origin(r)
        name = r["name"]
        if kind == "growth":
            if start > today:
                continue
            parts = []
            if r.get("age", True):
                parts.append(age_text(start, today))
            total = (today - start).days
            if r.get("days"):
                parts.append(f"出生 {total} 天")
            if r.get("weeks"):
                parts.append(f"出生 {total // 7} 周零 {total % 7} 天")
            if parts:
                lines.append(f"{name} " + " · ".join(parts))
            continue
        next_day = next_occurrence(r, today)
        remaining = (next_day - today).days if next_day else None
        if kind == "birthdays":
            if remaining == 0:
                suffix = f" · {age_text(start, today)}" if r.get("show_age") else ""
                lines.append(f"{name} 生日快乐！{suffix}")
            elif remaining is not None and remaining <= r.get("remind_days", 30):
                lines.append(f"距离{name}生日还有 {remaining} 天")
        else:
            mode = r.get("mode", "elapsed")
            if mode in ("elapsed", "both") and start <= today:
                lines.append(f"{name} {(today - start).days} 天")
            if mode in ("countdown", "both", "anniversary"):
                if remaining == 0:
                    lines.append(f"今天是{name}")
                elif mode != "anniversary" and remaining is not None and remaining <= r.get("remind_days", 365):
                    lines.append(f"距离{name}还有 {remaining} 天")
    return lines
