"""Configuration defaults."""
DOMAIN = "daily_brief"
MODULES = ["date", "weather", "alerts", "advice", "anniversaries", "birthdays", "growth", "custom"]
WEATHER_FIELDS = ["current", "today", "feels_like", "humidity", "wind", "rain", "cooling", "air", "uv", "visibility", "sun", "remaining", "tomorrow", "next24", "air_quality", "official_alerts", "minutely", "tomorrow_cooling", "tomorrow_rain"]
DEFAULTS = {
    "auto": True, "send_time": "07:27:00", "weekdays": [str(i) for i in range(7)],
    "title": "每日早报", "catchup": True, "catchup_until": "10:00:00",
    "modules": MODULES[:-1], "weather_fields": WEATHER_FIELDS[:10] + ["official_alerts"],
    "custom_text": "", "valid_minutes": None, "use_home": True,
    "place": "", "anniversaries": [], "birthdays": [], "growth": [],
    "channel": "none", "notification_data": {},
}
def settings(entry):
    return {**DEFAULTS, **entry.data, **entry.options}
