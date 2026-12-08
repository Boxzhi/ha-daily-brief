"""Consume the shared QWeather service; no provider credentials or HTTP client."""
from datetime import date, datetime, timedelta


def local_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def normalize_weather(result, today, place):
    data = result.get("data", {})
    current = data.get("current", {})
    daily = data.get("daily", [])
    day = local_date(current.get("time")) or (local_date(daily[0].get("time")) if daily else None) or today
    current = current if local_date(current.get("time")) == day else {}
    forecast = next((r for r in daily if local_date(r.get("time")) == day), {})
    if not current and not forecast:
        return None
    return {"source": "qweather", "weather_date": day.isoformat(), "place": place,
            "current": current, "today": forecast, "previous": {},
            "pm2_5": data.get("air", {}).get("pm2_5"),
            "aqi": data.get("air", {}).get("aqi"),
            "official_alerts": data.get("alerts", []),
            "attribution": result.get("attribution", [])}


async def shared_client(hass):
    # Optional integration: retain date/family notifications if weather is not installed.
    from custom_components.qweather_service import get_client
    return get_client(hass)


async def fetch_weather(hass, cfg, today):
    latitude = hass.config.latitude if cfg["use_home"] else cfg["latitude"]
    longitude = hass.config.longitude if cfg["use_home"] else cfg["longitude"]
    place = cfg.get("place") or (hass.config.location_name if cfg["use_home"] else "当地")
    try:
        client = await shared_client(hass)
        fields = cfg["weather_fields"]
        modules = cfg["modules"]
        parts = ["current", "daily"]
        if "alerts" in modules:
            parts.append("alerts")
            if "air" in fields:
                parts.append("air")
        response = await client.weather(latitude, longitude, parts=parts)
        weather = normalize_weather(response, today, place)
        if not weather:
            return None
        if "cooling" in fields and ("alerts" in modules or "advice" in modules):
            try:
                places = await client.reverse(latitude, longitude)
                location = places[0] if places else None
                if location and location.get("id"):
                    previous_day = (date.fromisoformat(weather["weather_date"])-timedelta(days=1)).isoformat()
                    history = await client.weather(latitude, longitude, parts=["history"],
                                                   location_id=location["id"], date=previous_day)
                    record = history.get("data", {}).get("history", {})
                    if record.get("consistent") and record.get("date") == previous_day:
                        weather["previous"] = record
                        weather["attribution"] = list(dict.fromkeys([*weather["attribution"], *history.get("attribution", [])]))
            except Exception:
                # Unverified history must not create a cooling alert.
                pass
        return weather
    except Exception:
        # No external fallback; date and other modules remain operational.
        return None


async def search_places(hass, query):
    client = await shared_client(hass)
    return await client.search(query)
