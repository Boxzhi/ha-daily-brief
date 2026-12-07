"""Pure business tests; no personal data."""
import importlib.util
import sys
import types
from pathlib import Path
from datetime import date
ROOT=Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief"
package=types.ModuleType("daily_brief")
package.__path__=[str(ROOT)]
sys.modules["daily_brief"]=package
from daily_brief.dates import age_parts, next_occurrence, lunar_date, family_lines
from daily_brief.formatter import render
from daily_brief.const import DEFAULTS

def test_month_end_age():
    assert age_parts(date(2020,1,31),date(2020,2,29))==(0,1,0)

def test_year_boundary():
    assert next_occurrence({"date":"2000-01-01"},date(2025,12,31))==date(2026,1,1)

def test_leap_solar():
    assert next_occurrence({"date":"2000-02-29"},date(2025,1,1))==date(2028,2,29)

def test_lunar_new_year():
    assert lunar_date(2024,1,1)==date(2024,2,10)
    r={"calendar":"lunar","year":2000,"month":1,"day":1}
    assert next_occurrence(r,date(2024,12,31))==date(2025,1,29)

def test_empty_modules():
    cfg={**DEFAULTS,"modules":[]}
    assert render(date(2025,1,1),None,cfg)==""

def test_weather_missing():
    text=render(date(2025,1,1),None,DEFAULTS)
    assert "天气暂时无法获取" in text
    assert "None" not in text

def test_weather_alerts():
    w={"place":"示例地区","current":{"temperature_2m":10,"weather_code":2,"relative_humidity_2m":50},
       "today":{"temperature_2m_max":12,"temperature_2m_min":2,"weather_code":61,"precipitation_probability_max":85},
       "previous":{"temperature_2m_max":18}}
    text=render(date(2025,1,1),w,DEFAULTS)
    assert "降水概率 85%" in text and "下降 6℃" in text
    assert "金句" not in text

def test_birthday_window():
    r={"date":"2000-01-20","name":"示例","remind_days":7}
    assert not family_lines("birthdays",[r],date(2025,1,1))
    assert "7 天" in family_lines("birthdays",[r],date(2025,1,13))[0]
    assert "生日快乐" in family_lines("birthdays",[r],date(2025,1,20))[0]
