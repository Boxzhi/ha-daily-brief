"""Normalize Open-Meteo geocoding results without inventing administrative levels."""
from .settings_config import coordinate

RESULT_COUNT = 30
FIELDS = ("id", "name", "admin1", "admin2", "admin3", "admin4", "country",
          "country_code", "feature_code", "latitude", "longitude")

def normalize_results(data):
    rows = data.get("results", [])
    if not isinstance(rows, list):
        return []
    result = []
    seen = set()
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        try:
            lat = coordinate(raw, "latitude", 90)
            lon = coordinate(raw, "longitude", 180)
        except (ValueError, OverflowError):
            continue
        name = raw.get("name")
        if lat is None or lon is None or not isinstance(name, str) or not name.strip():
            continue
        row = {key: raw.get(key) for key in FIELDS}
        row.update(name=name.strip(), latitude=lat, longitude=lon)
        for key in ("admin1", "admin2", "admin3", "admin4", "country", "country_code", "feature_code"):
            value = row[key]
            row[key] = value.strip() if isinstance(value, str) else ""
        ident = row["id"]
        key = ("id", ident) if isinstance(ident, int) and not isinstance(ident, bool) else (name, lat, lon)
        if key in seen:
            continue
        seen.add(key)
        # Keep source order and only use explicitly returned administrative names.
        parents = []
        for field in ("country", "admin1", "admin2", "admin3", "admin4"):
            value = row[field]
            if value and value != row["name"] and value not in parents:
                parents.append(value)
        row["administration"] = " · ".join(parents)
        row["label"] = " · ".join([*parents, row["name"]])
        result.append(row)
        if len(result) >= RESULT_COUNT:
            break
    return result
