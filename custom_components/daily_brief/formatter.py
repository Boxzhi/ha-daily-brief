"""Concise text rendering. Missing data are omitted, never fabricated."""
from .dates import family_lines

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
    return isinstance(v, (int, float)) and not isinstance(v, bool)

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

def weather_sections(w, cfg):
    fields = cfg["weather_fields"]
    basic, alerts, advice = [], [], []
    if not w:
        return ["天气暂时无法获取"], [], []
    c, d, p = w.get("current",{}), w.get("today",{}), w.get("previous",{})
    condition = c.get("condition")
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
    alerts.extend(official_alert_lines(w.get("official_alerts", [])))
    if "rain" in fields:
        rain_parts = []
        for title, key in (("白天","daytime_probability"),("夜间","nighttime_probability")):
            rain = d.get(key)
            if num(rain) and rain >= 60:
                rain_parts.append(f"{title} {fmt(rain)}%")
        if rain_parts:
            alerts.append("☔ 降水概率 " + " · ".join(rain_parts))
            advice.append("出门带伞")
    old = p.get("temperature_max")
    if "cooling" in fields and p.get("consistent") and num(old) and num(hi) and old-hi >= 5:
        alerts.append(f"🌡️ 最高气温较昨日附近站点低{fmt(old-hi)}℃")
        advice.append("注意添衣保暖")
    uv = d.get("uv_index")
    if "uv" in fields and num(uv) and uv >= 6: alerts.append(f"☀️ 紫外线较强（{fmt(uv)}）")
    vis = c.get("visibility")
    if "visibility" in fields and num(vis) and vis < 1: alerts.append(f"🌫️ 能见度较低（{fmt(vis*1000)} 米）")
    pm = w.get("pm2_5")
    if "air" in fields and num(pm) and pm > 75: alerts.append(f"😷 PM2.5 浓度偏高（{fmt(pm)} μg/m³）")
    if num(hi) and num(lo) and hi-lo >= 10: advice.append("早晚温差较大，适时增减衣物")
    return basic, alerts, ["，".join(advice) + "。"] if advice else []

def render(today, weather, cfg):
    basic, alerts, advice = weather_sections(weather, cfg)
    if weather and weather.get("weather_date",today.isoformat())!=today.isoformat():
        basic.insert(1,"当地天气日期："+weather["weather_date"])
    blocks = {
        "date": [f"{today.month}月{today.day}日 · 星期{'一二三四五六日'[today.weekday()]}"],
        "weather": basic, "alerts": alerts, "advice": advice,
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
    if weather and weather.get("source") == "qweather" and any(blocks[k] for k in ("weather","alerts","advice") if k in cfg["modules"]):
        # Keep mandatory attribution in a compact block.
        url = "https://developer.qweather.com/attribution.html"
        credits = ["和风天气 " + url]
        aliases = {"QWeather", "和风天气", url, "QWeather · " + url}
        for value in weather.get("attribution", []):
            if isinstance(value, str) and value and value not in aliases and value not in credits:
                credits.append(value)
        if "alerts" in cfg["modules"] and weather.get("official_alerts"):
            publisher = "国家预警信息发布中心"
            disclaimer = "当前预警数据可能存在延迟或信息过时，以官方数据发布为准。"
            if publisher not in credits:
                credits.append(publisher)
            if disclaimer not in credits:
                credits.append(disclaimer)
        sections.append("\n".join(credits))
    return "\n\n".join(sections)
