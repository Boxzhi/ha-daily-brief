"""Validate normalized QWeather city/district results for the existing selector."""
from .settings_config import coordinate

RESULT_COUNT = 20


def normalize_results(data):
    if not isinstance(data, list):
        return []
    result, seen = [], set()
    for raw in data:
        if not isinstance(raw, dict):
            continue
        try:
            lat, lon = coordinate(raw, "latitude", 90), coordinate(raw, "longitude", 180)
        except (ValueError, OverflowError):
            continue
        name, ident = raw.get("name"), raw.get("id")
        if lat is None or lon is None or not isinstance(name, str) or not name.strip():
            continue
        key = ident if isinstance(ident, str) and ident else (name, lat, lon)
        if key in seen:
            continue
        seen.add(key)
        parents = []
        for value in (raw.get("country"), raw.get("province"), raw.get("city")):
            if isinstance(value, str) and value and value != name and value not in parents:
                parents.append(value)
        if parents and parents[0] == "中国":
            parents.pop(0)
        label = " · ".join([*parents, name])
        result.append({"id": ident, "name": name, "country": raw.get("country"),
                       "province": raw.get("province"), "city": raw.get("city"),
                       "latitude": lat, "longitude": lon, "timezone": raw.get("timezone"),
                       "administration": " · ".join(parents), "label": label})
        if len(result) >= RESULT_COUNT:
            break
    return result
