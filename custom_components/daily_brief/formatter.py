"""Concise text rendering. Missing data are omitted, never fabricated."""
from .dates import family_lines

def label(code):
    if code == 0: return "晴"
    if code == 1: return "晴间多云"
    if code == 2: return "多云"
    if code == 3: return "阴"
    if code in (45, 48): return "雾"
    if code in (51, 53, 55, 56, 57): return "毛毛雨"
    if code in (61, 63, 65, 66, 67): return "雨"
    if code in (71, 73, 75, 77, 85, 86): return "雪"
    if code in (80, 81, 82): return "阵雨"
    if code in (95, 96, 99): return "雷暴"
    return ""

def icon(code):
    return {"晴":"☀️","晴间多云":"🌤","多云":"⛅","阴":"☁️","雾":"🌫️","毛毛雨":"🌦️","雨":"🌧️","雪":"❄️","阵雨":"🌦️","雷暴":"⛈️"}.get(label(code),"🌡️")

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
    code = c.get("weather_code")
    place = w.get("place") or "当地"
    basic.append(f"{icon(code)} {place}")
    t = c.get("temperature_2m")
    if "current" in fields:
        text = " ".join(x for x in [label(code), f"{fmt(t)}℃" if num(t) else ""] if x)
        if text: basic.append("当前：" + text)
    hi, lo = d.get("temperature_2m_max"), d.get("temperature_2m_min")
    if "today" in fields:
        today_label = label(d.get("weather_code"))
        if "current" in fields and today_label and today_label == label(code) and num(lo) and num(hi):
            today_label = ""
        text = " ".join(x for x in [today_label, f"{fmt(lo)}～{fmt(hi)}℃" if num(lo) and num(hi) else ""] if x)
        if text: basic.append("今日：" + text)
    parts = []
    if "feels_like" in fields and num(c.get("apparent_temperature")): parts.append(f"体感 {fmt(c['apparent_temperature'])}℃")
    if "humidity" in fields and num(c.get("relative_humidity_2m")): parts.append(f"湿度 {fmt(c['relative_humidity_2m'])}%")
    if parts: basic.append(" · ".join(parts))
    if "wind" in fields:
        text = wind(c.get("wind_direction_10m"), c.get("wind_speed_10m"))
        if text: basic.append(text)
    if "sun" in fields and d.get("sunrise") and d.get("sunset"):
        basic.append(f"日出 {d['sunrise'][-5:]} · 日落 {d['sunset'][-5:]}")
    rain = d.get("precipitation_probability_max")
    if "rain" in fields and num(rain) and rain >= 60:
        alerts.append(f"☔ 降水概率 {fmt(rain)}%")
        advice.append("出门带伞")
    old = p.get("temperature_2m_max")
    if "cooling" in fields and num(old) and num(hi) and old-hi >= 5:
        alerts.append(f"🌡️ 最高气温较昨日下降{fmt(old-hi)}℃")
        advice.append("注意添衣保暖")
    uv = d.get("uv_index_max")
    if "uv" in fields and num(uv) and uv >= 6: alerts.append(f"☀️ 紫外线较强（{fmt(uv)}）")
    vis = c.get("visibility")
    if "visibility" in fields and num(vis) and vis < 1000: alerts.append(f"🌫️ 能见度较低（{fmt(vis)} 米）")
    pm = w.get("pm2_5")
    if "air" in fields and num(pm) and pm > 75: alerts.append(f"😷 PM2.5 预测浓度偏高（{fmt(pm)} μg/m³）")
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
    return "\n\n".join(sections)
