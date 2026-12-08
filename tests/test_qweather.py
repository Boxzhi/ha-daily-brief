"""Regression tests for QWeather-only adapter and rendering."""
import asyncio
import sys
import types
from pathlib import Path
from datetime import date
from unittest.mock import AsyncMock, patch

package = types.ModuleType("daily_brief")
package.__path__ = [str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from daily_brief.weather import fetch_weather, normalize_weather, search_places
from daily_brief.formatter import render
from daily_brief.const import DEFAULTS

TODAY = date(2026,12,8)
RESPONSE = {"source":"qweather", "data":{
    "current":{"time":"2026-12-08T07:15+08:00","temperature":8.2,"condition":"fog","text":"雾","visibility":0.7},
    "daily":[{"time":"2026-12-08T00:00+08:00","temperature":12,"templow":7,"text":"小雨",
              "daytime_probability":8,"nighttime_probability":83,"sunrise":"2026-12-08T06:53+08:00","sunset":"2026-12-08T17:19+08:00"}],
    "air":{"pm2_5":80},
    "alerts":[{"eventType":{"name":"大风"},"color":{"code":"blue"},"severity":"minor"},
              {"eventType":{"name":"大风"},"color":{"code":"blue"},"severity":"minor"}]}}
HASS = types.SimpleNamespace(config=types.SimpleNamespace(latitude=28,longitude=116,location_name="家庭"))
CFG = {**DEFAULTS, "weather_fields":DEFAULTS["weather_fields"]+["sun"]}


def test_normalization_and_rendering():
    w=normalize_weather(RESPONSE,TODAY,"临川")
    text=render(TODAY,w,CFG)
    assert "当前：雾 8.2℃" in text and "日出 06:53 · 日落 17:19" in text
    assert "降水概率 夜间 83%" in text and "白天 83%" not in text
    assert text.count("大风蓝色预警")==1
    assert "700 米" in text and "PM2.5 浓度偏高" in text
    assert "和风天气" not in text and "https://developer.qweather.com/attribution.html" not in text


def test_history_and_shared_provider():
    async def run():
        client=types.SimpleNamespace(
            weather=AsyncMock(side_effect=[RESPONSE,{"data":{"history":{"date":"2026-12-07","temperature_max":31,"consistent":True}}}]),
            reverse=AsyncMock(return_value=[{"id":"101240412"}]),
            search=AsyncMock(return_value=[{"id":"101240412"}]))
        with patch("daily_brief.weather.shared_client", AsyncMock(return_value=client)):
            w=await fetch_weather(HASS,CFG,TODAY)
            assert w["previous"]["temperature_max"]==31
            assert "附近站点低19℃" in render(TODAY,w,CFG)
            assert client.weather.await_args_list[1].kwargs["location_id"]=="101240412"
            assert await search_places(HASS,"临川")==[{"id":"101240412"}]
        with patch("daily_brief.weather.shared_client", AsyncMock(side_effect=ImportError)):
            assert await fetch_weather(HASS,CFG,TODAY) is None
    asyncio.run(run())


def test_attribution_metadata_does_not_enter_message():
    disclaimer = "当前预警数据可能存在延迟或信息过时，以官方数据发布为准。"
    url = "https://developer.qweather.com/attribution.html"
    credits = ["QWeather · " + url, url, "QWeather", "国家预警信息发布中心",
               disclaimer, "其他数据提供方"]
    w = normalize_weather({**RESPONSE, "attribution": credits}, TODAY, "临川")
    baseline = normalize_weather(RESPONSE, TODAY, "临川")
    message = render(TODAY, w, CFG)
    assert message == render(TODAY, baseline, CFG)
    assert w["attribution"] == credits
    assert all(value not in message for value in credits)
    assert "和风天气" not in message
    assert "大风蓝色预警" in message
    assert not message.endswith("\n")
    cfg = {**CFG, "anniversaries": [{"name":"示例纪念日","date":"2024-12-08"}]}
    assert render(TODAY,w,cfg) == render(TODAY,baseline,cfg)


def test_optional_message_title():
    from daily_brief.settings_config import section_view, normalize_section
    basic = section_view("basic", DEFAULTS)
    assert normalize_section("basic", {**basic, "title": ""})["title"] == ""
