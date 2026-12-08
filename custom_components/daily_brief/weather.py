"""Asynchronous Open-Meteo weather and optional modeled PM2.5."""
import asyncio
import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession

FORECAST = "https://api.open-meteo.com/v1/forecast"
AIR = "https://air-quality-api.open-meteo.com/v1/air-quality"

async def request(session, url, params):
    for attempt in range(2):
        try:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=12)) as response:
                response.raise_for_status()
                data = await response.json()
                if isinstance(data, dict) and not data.get("error"):
                    return data
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            pass
        if not attempt:
            await asyncio.sleep(1)
    return {}

def day_at(daily, day):
    try:
        i = daily["time"].index(day)
    except (KeyError, ValueError, TypeError):
        return {}
    return {k:v[i] for k,v in daily.items() if isinstance(v,list) and len(v)>i}

async def fetch_weather(hass, cfg, today):
    latitude = hass.config.latitude if cfg["use_home"] else cfg["latitude"]
    longitude = hass.config.longitude if cfg["use_home"] else cfg["longitude"]
    place = cfg.get("place") or (hass.config.location_name if cfg["use_home"] else "当地")
    params = {"latitude":latitude,"longitude":longitude,"timezone":"auto"}
    session = async_get_clientsession(hass)
    forecast = request(session, FORECAST, {**params,"past_days":1,"forecast_days":1,
        "current":"temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m,visibility",
        "daily":"weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,uv_index_max,sunrise,sunset"})
    if "air" in cfg["weather_fields"] and "alerts" in cfg["modules"]:
        data, air = await asyncio.gather(forecast, request(session,AIR,{**params,"current":"pm2_5","forecast_days":1}))
    else:
        data, air = await forecast, {}
    daily = data.get("daily",{})
    from datetime import timedelta
    c = data.get("current",{})
    from datetime import date
    try:
        local_day=date.fromisoformat(str(c.get("time",""))[:10])
    except ValueError:
        local_day=today
    today=local_day
    d = day_at(daily,today.isoformat())
    if not str(c.get("time","")).startswith(today.isoformat()):
        c = {}
    if not c and not d: return None
    return {"weather_date":today.isoformat(),"place":place,"current":c,"today":d,"previous":day_at(daily,(today-timedelta(days=1)).isoformat()),
        "pm2_5":air.get("current",{}).get("pm2_5") if str(air.get("current",{}).get("time","")).startswith(today.isoformat()) else None}
