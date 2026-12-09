"""Concise text rendering. Missing data are omitted, never fabricated."""
from .dates import family_lines
from datetime import datetime, timedelta, timezone
from math import isfinite

def icon(condition):
    return {"sunny":"☀️","clear-night":"🌙","partlycloudy":"⛅","cloudy":"☁️",
            "fog":"🌫️","rainy":"🌧️","pouring":"🌧️","snowy":"❄️","snowy-rainy":"🌨️",
            "lightning":"⛈️","lightning-rainy":"⛈️","exceptional":"⚠️"}.get(condition,"🌡️")


def clock(value):
    from datetime import datetime
    try:
        return datetime.fromisoformat(value.replace("Z","+00:00")).strftime("%H:%M")
    except (AttributeError, TypeError, ValueError):
        return None


def official_alert_lines(rows):
    result, seen = [], set()
    colors = {"blue":"蓝色","yellow":"黄色","orange":"橙色","red":"红色"}
    for row in rows:
        event = (row.get("eventType") or {}).get("name")
        color = colors.get((row.get("color") or {}).get("code"))
        headline = row.get("headline")
        if event and color:
            name = event + color + "预警"
        elif headline:
            name = headline
        else:
            continue
        key = (name, row.get("severity"))
        if key not in seen:
            seen.add(key)
            result.append("⚠️ " + name)
    return result


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v)

def fmt(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if num(v) else ""

def wind(deg, speed):
    directions = ["北","东北","东","东南","南","西南","西","西北"]
    if not num(speed): return ""
    if speed < 1: return "微风"
    direction = directions[int((deg + 22.5) // 45) % 8] + "风" if num(deg) else "风速"
    thresholds = [1,6,12,20,29,39,50,62,75,89,103,118]
    level = sum(speed >= n for n in thresholds)
    return f"{direction} {level}级"

def stamp(value):
    try:
        t=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        return t if t.tzinfo is not None else None
    except (ValueError,TypeError):
        return None


def forecast_line(label, data):
    hi,lo=data.get("temperature"),data.get("templow")
    text=" ".join(x for x in [data.get("text"),f"{fmt(lo)}～{fmt(hi)}℃" if num(lo) and num(hi) else ""] if x)
    return label+"："+text if text else None


def hourly_line(label, rows):
    if not rows: return None
    temps=[r.get("temperature") for r in rows if num(r.get("temperature"))]
    times=[stamp(r.get("time")) for r in rows]
    if not temps or not all(times): return None
    # Explicit interval and sample count: do not claim complete coverage.
    conditions=[]
    for row in rows:
        condition=row.get("text")
        if condition and (not conditions or conditions[-1]!=condition): conditions.append(condition)
    return f"{label}（{times[0]:%m-%d %H:%M}～{times[-1]:%m-%d %H:%M}，{len(rows)}小时预报点）："+("转".join(conditions)+" " if conditions else "")+f"{fmt(min(temps))}～{fmt(max(temps))}℃"


def weather_sections(w, cfg):
    fields = cfg["weather_fields"]
    basic, alerts, advice = [], [], []
    if not w:
        return ["天气暂时无法获取"], [], []
    c, d, p = w.get("current",{}), w.get("today",{}), w.get("previous",{})
    tomorrow=w.get("tomorrow",{})
    local_now=stamp(w.get("local_time"))
    hourly=[row for row in w.get("hourly",[]) if stamp(row.get("time")) and (local_now is None or stamp(row["time"])>=local_now)]
    condition = c.get("condition") or (tomorrow.get("condition") if "tomorrow" in fields else d.get("condition"))
    place = w.get("place") or "当地"
    basic.append(f"{icon(condition)} {place}")
    t = c.get("temperature")
    if "current" in fields:
        text = " ".join(x for x in [c.get("text"), f"{fmt(t)}℃" if num(t) else ""] if x)
        if text: basic.append("当前：" + text)
    hi, lo = d.get("temperature"), d.get("templow")
    if "today" in fields:
        today_label = d.get("text")
        if "current" in fields and today_label and today_label == c.get("text") and num(lo) and num(hi):
            today_label = ""
        text = " ".join(x for x in [today_label, f"{fmt(lo)}～{fmt(hi)}℃" if num(lo) and num(hi) else ""] if x)
        if text: basic.append("今日：" + text)
    if "tomorrow" in fields:
        line=forecast_line("明日",tomorrow)
        if line: basic.append(line)
    if "remaining" in fields and local_now:
        line=hourly_line("今日剩余时段",[row for row in hourly if stamp(row["time"]).date()==local_now.date()])
        if line: basic.append(line)
    if "next24" in fields and local_now:
        line=hourly_line("未来24小时内",[row for row in hourly if stamp(row["time"])<local_now+timedelta(hours=24)])
        if line: basic.append(line)
    if "air_quality" in fields and num(w.get("aqi")):
        basic.append("AQI "+fmt(w["aqi"])+(f" · PM2.5 {fmt(w['pm2_5'])} μg/m³" if num(w.get("pm2_5")) else ""))
    parts = []
    if "feels_like" in fields and num(c.get("feels_like")): parts.append(f"体感 {fmt(c['feels_like'])}℃")
    if "humidity" in fields and num(c.get("humidity")): parts.append(f"湿度 {fmt(c['humidity'])}%")
    if parts: basic.append(" · ".join(parts))
    if "wind" in fields:
        text = wind(c.get("wind_bearing"), c.get("wind_speed"))
        if text: basic.append(text)
    sunrise, sunset = clock(d.get("sunrise")), clock(d.get("sunset"))
    if "sun" in fields and sunrise and sunset:
        basic.append(f"日出 {sunrise} · 日落 {sunset}")
    if "official_alerts" in fields:
        alerts.extend(official_alert_lines(w.get("official_alerts", [])))
    if "rain" in fields:
        rain_parts = []
        for title, key in (("白天","daytime_probability"),("夜间","nighttime_probability")):
            rain = d.get(key)
            sunset_at=stamp(d.get("sunset"))
            if local_now and title=="白天" and sunset_at and local_now>=sunset_at: continue
            if num(rain) and rain >= 60:
                rain_parts.append(f"{title} {fmt(rain)}%")
        if rain_parts:
            alerts.append("☔ 降水概率 " + " · ".join(rain_parts))
            advice.append("出门带伞")
    if "minutely" in fields and local_now:
        minute=w.get("minutely") or {}
        update=stamp(minute.get("time"))
        points=[]
        if update and 0<=(local_now-update).total_seconds()<=900:
            for row in minute.get("points",[]):
                t=stamp(row.get("fxTime"))
                try: amount=float(row.get("precip"))
                except (ValueError,TypeError): continue
                if t and local_now<=t<=local_now+timedelta(hours=2) and isfinite(amount) and amount>0: points.append(t)
        if points:
            minutes=max(0,int((min(points)-local_now).total_seconds()/60))
            alerts.append(f"☔ 未来两小时内预计有降水（约{minutes}分钟后的预报点）")
            if "出门带伞" not in advice: advice.append("出门带伞")
    next_hi=tomorrow.get("temperature")
    if "tomorrow_cooling" in fields and num(hi) and num(next_hi) and hi-next_hi>=5:
        alerts.append(f"🌡️ 明日预报最高温较今日低{fmt(hi-next_hi)}℃")
        if "注意添衣保暖" not in advice: advice.append("注意添衣保暖")
    if "tomorrow_rain" in fields:
        parts=[name+" "+fmt(tomorrow[key])+"%" for name,key in (("白天","daytime_probability"),("夜间","nighttime_probability")) if num(tomorrow.get(key)) and tomorrow[key]>=60]
        if parts: alerts.append("☔ 明日降水概率 "+" · ".join(parts))
    old = p.get("temperature_max")
    if "cooling" in fields and p.get("consistent") and num(old) and num(hi) and old-hi >= 5:
        alerts.append(f"🌡️ 最高气温较昨日附近站点低{fmt(old-hi)}℃")
        if "注意添衣保暖" not in advice: advice.append("注意添衣保暖")
    uv = d.get("uv_index")
    if "uv" in fields and num(uv) and uv >= 6: alerts.append(f"☀️ 紫外线较强（{fmt(uv)}）")
    vis = c.get("visibility")
    if "visibility" in fields and num(vis) and vis < 1: alerts.append(f"🌫️ 能见度较低（{fmt(vis*1000)} 米）")
    pm = w.get("pm2_5")
    if "air" in fields and num(pm) and pm > 75: alerts.append(f"😷 PM2.5 浓度偏高（{fmt(pm)} μg/m³）")
    if set(fields)&{"today","cooling","tomorrow_cooling"} and num(hi) and num(lo) and hi-lo >= 10: advice.append("早晚温差较大，适时增减衣物")
    if len(basic)==1:
        display_fields={"current","today","feels_like","humidity","wind","sun","remaining","tomorrow","next24","air_quality"}
        basic=["天气暂时无法获取"] if set(fields)&display_fields and w.get("errors") else []
    return basic, alerts, ["，".join(advice) + "。"] if advice else []

def render(today, weather, cfg):
    basic, alerts, advice = weather_sections(weather, cfg)
    if basic and weather and weather.get("local_time_known",True) and weather.get("weather_date",today.isoformat())!=today.isoformat():
        basic.insert(1,"当地天气日期："+weather["weather_date"])
    blocks = {
        "date": [f"{today.month}月{today.day}日 · 星期{'一二三四五六日'[today.weekday()]}"],
        "weather": basic, "alerts": alerts, "advice": advice,
        "custom": [cfg.get("custom_text","").strip()] if cfg.get("custom_text","").strip() else [],
        **{k: family_lines(k, cfg[k], today) for k in ("anniversaries","birthdays","growth")},
    }
    # Compact only adjacent related modules, preserving the configured order.
    groups = {"alerts": "reminder", "advice": "reminder",
              "anniversaries": "family", "birthdays": "family", "growth": "family"}
    sections = []
    previous = None
    for key in cfg["modules"]:
        if key not in blocks or not blocks[key]:
            continue
        group = groups.get(key, key)
        body = "\n".join(blocks[key])
        if sections and previous == group:
            sections[-1] += "\n" + body
        else:
            sections.append(body)
        previous = group
    return "\n\n".join(sections)
