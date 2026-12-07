"""Calendar metadata for the isolated Daily Brief frontend."""
from datetime import date
from .dates import lunar_date

def lunar_months(year: int, today: date):
    """Return existing lunar months and their lengths, in chronological order."""
    if not 1900 <= year <= 2099:
        raise ValueError("Lunar year outside supported range")
    months = []
    for month in range(1, 13):
        for leap in (False, True):
            try:
                start = lunar_date(year, month, 1, leap)
            except ValueError:
                continue
            try:
                lunar_date(year, month, 30, leap)
                length = 30
            except ValueError:
                length = 29
            months.append({"month": month, "leap": leap, "days": length,
                "past_days": max(0, min(length, (today - start).days + 1)),
                "weekday": (start.weekday() + 1) % 7})
    return months
