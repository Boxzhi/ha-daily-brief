"""Consume the shared QWeather service; no provider credentials or HTTP client."""
from datetime import date, datetime, timedelta, timezone


def timestamp(value):
    try:
        parsed=datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return parsed if parsed.tzinfo is not None else None
    except (ValueError,TypeError):
        return None


def local_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def normalize_weather(result, today, place, now=None):
    data=result.get("data",{})
    current=data.get("current",{})
    daily=data.get("daily",[])
    hourly=data.get("hourly",[])
    stamp=timestamp(current.get("time")) or next((t for row in daily if (t:=timestamp(row.get("time")))),None) or next((t for row in hourly if (t:=timestamp(row.get("time")))),None)
    # Production uses actual target-local time; explicit test dates remain deterministic.
    # Without target-local forecast timestamps, keep absolute time only for relative checks.
    local_now=now.astimezone(stamp.tzinfo) if now is not None and stamp else now
    day=local_now.date() if local_now else (local_date(current.get("time")) or (local_date(daily[0].get("time")) if daily else None) or today)
    current=current if local_date(current.get("time"))==day else {}
    forecast=next((r for r in daily if local_date(r.get("time"))==day),{})
    tomorrow=next((r for r in daily if local_date(r.get("time"))==day+timedelta(days=1)),{})
    future=[]
    for row in hourly:
        t=timestamp(row.get("time"))
        if t and (local_now is None or t>=local_now):
            future.append((t,row))
    future.sort(key=lambda item:item[0])
    unique={t:row for t,row in future}
    future=list(unique.items())
    air=data.get("air",{})
    if not any((current,forecast,tomorrow,future,air,"alerts" in data,data.get("minutely"))):
        return None
    return {"source":"qweather","weather_date":day.isoformat(),"place":place,
            "local_time":local_now.isoformat() if local_now else None,"local_time_known":bool(stamp),
            "current":current,"today":forecast,"tomorrow":tomorrow,"previous":{},
            "hourly":[row for _,row in future],"minutely":data.get("minutely",{}),
            "pm2_5":air.get("pm2_5"),"aqi":air.get("aqi"),
            "official_alerts":data.get("alerts",[]),"errors":result.get("errors",{}),
            "attribution":result.get("attribution",[])}


def requested_parts(cfg):
    fields = cfg["weather_fields"]
    modules = cfg["modules"]
    parts=[]
    display="weather" in modules
    reminders=bool(set(modules)&{"alerts","advice"})
    if (display and set(fields)&{"current","feels_like","humidity","wind"}) or (reminders and "visibility" in fields): parts.append("current")
    if (display and set(fields)&{"today","sun","tomorrow"}) or (reminders and set(fields)&{"today","rain","cooling","uv","tomorrow_cooling","tomorrow_rain"}): parts.append("daily")
    if display and set(fields)&{"remaining","next24"}: parts.append("hourly")
    if "alerts" in modules and "official_alerts" in fields: parts.append("alerts")
    if ("air_quality" in fields and display) or ("air" in fields and "alerts" in modules): parts.append("air")
    if "minutely" in fields and set(modules)&{"alerts","advice"}: parts.append("minutely")
    return parts


async def shared_client(hass):
    # Optional integration: retain date/family notifications if weather is not installed.
    from custom_components.qweather_service import get_client
    return get_client(hass)


async def fetch_weather(hass, cfg, today, *, now=None, clock=None):
    latitude = hass.config.latitude if cfg["use_home"] else cfg["latitude"]
    longitude = hass.config.longitude if cfg["use_home"] else cfg["longitude"]
    place = cfg.get("place") or (hass.config.location_name if cfg["use_home"] else "当地")
    try:
        client = await shared_client(hass)
        fields = cfg["weather_fields"]
        modules = cfg["modules"]
        parts=requested_parts(cfg)
        if not parts: return None
        response=await client.weather(latitude,longitude,parts=parts)
        weather=normalize_weather(response,today,place,clock() if clock else now)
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
