"""Pure schedule/override regression coverage."""
import sys,types
from pathlib import Path
from datetime import datetime,timedelta,timezone,date
import pytest
package=types.ModuleType("daily_brief")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from daily_brief.const import DEFAULTS,MODULES
from daily_brief.profiles import migrate,normalize_profile,recipient_config,collection_changes
from daily_brief.schedule import effective_profile,due,delivery_deadline
from daily_brief.formatter import render
from daily_brief.weather import normalize_weather

TZ=timezone(timedelta(hours=8))
def at(h,m,day=9): return datetime(2026,12,day,h,m,tzinfo=TZ)
def profile():
    p=migrate(DEFAULTS)["profiles"][0]
    return {**p,"recipient_ids":["a","b"],"recipient_overrides":{"b":{"send_time":"08:00:00","catchup_until":"09:00:00","title":"","modules":["custom"],"module_order":MODULES,"custom_text":"私有内容"}}}

def test_inheritance_and_empty_value():
    p=normalize_profile(profile(),{"default-profile":{}},{"a","b"})
    a,b=effective_profile(p,"a"),effective_profile(p,"b")
    assert a["send_time"]=="07:27:00" and b["send_time"]=="08:00:00"
    assert b["title"]=="" and b["modules"]==["custom"]
    cfg=migrate(DEFAULTS)
    assert render(date(2026,12,9),None,recipient_config(cfg,p,{"id":"b"}))=="私有内容"
    assert not effective_profile({**p,"auto":False},"b")["auto"]
    assert not due({**b,"weekdays":["0"]},at(8,0),at(7,0))

def test_independent_windows_and_expiry():
    p=profile()
    a,b=effective_profile(p,"a"),effective_profile(p,"b")
    assert due(a,at(7,27),at(7,0)) and not due(b,at(7,27),at(7,0))
    assert due(b,at(8,0),at(7,0))
    assert due(b,at(8,59),at(7,0)) and not due(b,at(9,0),at(7,0))
    assert not due(b,at(8,10),at(8,5))
    assert due(b,at(8,0,10),at(8,5))
    assert not due({**b,"catchup":False},at(8,1),at(7,0))
    assert delivery_deadline(b,at(8,0))==at(9,0)
    assert delivery_deadline({**b,"valid_minutes":10},at(8,0))==at(8,10)
    assert delivery_deadline({**b,"send_time":"23:59:00","catchup":False},at(23,59))==at(0,0,10)

def test_override_validation_and_removal():
    p=profile()
    for override in ({"unknown":"x"},{"send_time":"11:00"},{"weekdays":[]},{"modules":["custom"]},{"custom_text":"x"*2001}):
        with pytest.raises(ValueError):
            normalize_profile({**p,"recipient_overrides":{"b":override}},{"default-profile":{}},{"a","b"})
    cfg=migrate(DEFAULTS);cfg["profiles"]=[p]
    changes=collection_changes("recipients",[{"id":"a"}],cfg)
    assert changes["profiles"][0]["recipient_overrides"]=={}
    assert changes["profiles"][0]["recipient_ids"]==["a"]

def test_migration_preserves_default_content():
    cfg=migrate(DEFAULTS)
    old={**cfg,"profiles":[{k:v for k,v in cfg["profiles"][0].items() if k not in ("recipient_overrides","custom_text","valid_minutes")}]}
    old["profiles"][0]["module_order"]=MODULES[:-1]
    old["profiles"][0]["weather_fields"]=["current","today"]
    updated=migrate(old)
    assert updated["profiles"][0]["weather_fields"]==["current","today","official_alerts"]
    assert updated["profiles"][0]["modules"]==old["profiles"][0]["modules"]
    assert migrate(updated)==updated

def test_future_weather_and_stale_minute():
    current=at(20,0)
    data={"daily":[{"time":at(0,0).isoformat(),"temperature":15,"templow":8,"daytime_probability":90,"nighttime_probability":80,"sunset":at(17,30).isoformat()},
                   {"time":at(0,0,10).isoformat(),"temperature":8,"templow":2,"text":"雨","daytime_probability":95}],
          "hourly":[{"time":at(19,0).isoformat(),"temperature":100,"text":"过期"},{"time":at(21,0).isoformat(),"temperature":8,"text":"雨"},{"time":at(0,0,10).isoformat(),"temperature":4,"text":"晴"}],
          "minutely":{"time":at(19,0).isoformat(),"points":[{"fxTime":at(20,30).isoformat(),"precip":"1"}]}}
    w=normalize_weather({"data":data},current.date(),"示例",current)
    cfg={**DEFAULTS,"weather_fields":["remaining","tomorrow","next24","rain","tomorrow_cooling","tomorrow_rain","minutely"],"modules":["weather","alerts","advice"]}
    result=render(current.date(),w,cfg)
    assert "明日：雨 2～8℃" in result and "明日预报最高温较今日低7℃" in result
    assert "过期" not in result and "100℃" not in result and "未来两小时内预计" not in result
    assert "降水概率 白天 90%" not in result and "夜间 80%" in result
    assert "明日降水概率 白天 95%" in result and "2小时预报点" in result
    assert "21:00" in result

def test_target_local_date():
    now=at(0,30,10)
    tz=timezone(timedelta(hours=-5))
    local=now.astimezone(tz)
    w=normalize_weather({"data":{"current":{"time":local.isoformat(),"temperature":5}}},now.date(),"异地",now)
    assert w["weather_date"]=="2026-12-09"

def test_dst_nonexistent_and_fold():
    from zoneinfo import ZoneInfo
    tz=ZoneInfo("America/New_York")
    p={**profile(),"send_time":"02:30:00","catchup_until":"04:00:00"}
    now=datetime(2026,3,8,3,30,tzinfo=tz)
    assert not due(p,now,now.replace(hour=0,minute=0))


def test_terminal_attempt_and_exact_deadline():
    from daily_brief.schedule import terminal_attempt
    for value in ("cancelled","expired_before_dispatch",None):
        assert not terminal_attempt(value)
    for value in ("sending","delivery_unknown","dispatched","skipped_empty"):
        assert terminal_attempt(value)
    p=effective_profile(profile(),"b")
    assert not due(p,at(9,0),at(7,0))
    assert not due({**p,"catchup":False},at(8,1),at(7,0))

def test_hourly_return_to_previous_condition():
    from daily_brief.formatter import hourly_line
    rows=[{"time":at(12+i,0).isoformat(),"temperature":10+i,"text":text} for i,text in enumerate(("晴","晴","雨","晴"))]
    assert "晴转雨转晴" in hourly_line("未来",rows)

def test_minutely_only_relative_time():
    now=at(8,0)
    w=normalize_weather({"data":{"minutely":{"time":now.isoformat(),"points":[{"fxTime":at(8,10).isoformat(),"precip":"0.4"}]}}},now.date(),"异地",now)
    assert not w["local_time_known"]
    cfg={**DEFAULTS,"modules":["alerts"],"weather_fields":["minutely"]}
    assert "约10分钟后" in render(now.date(),w,cfg)


def test_no_weather_fields_no_provider_requests():
    from daily_brief.weather import requested_parts
    assert requested_parts({**DEFAULTS,"modules":["custom"],"weather_fields":DEFAULTS["weather_fields"]})==[]
    assert requested_parts({**DEFAULTS,"modules":["weather"],"weather_fields":[]})==[]
    assert requested_parts({**DEFAULTS,"modules":["alerts"],"weather_fields":["minutely"]})==["minutely"]
