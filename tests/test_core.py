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
    w={"place":"示例地区","current":{"temperature":10,"condition":"partlycloudy","text":"多云","humidity":50},
       "today":{"temperature":12,"templow":2,"condition":"rainy","text":"雨","daytime_probability":85},
       "previous":{"consistent":True,"temperature_max":18}}
    text=render(date(2025,1,1),w,DEFAULTS)
    assert "降水概率 白天 85%" in text and "低6℃" in text
    assert "金句" not in text

def test_birthday_window():
    r={"date":"2000-01-20","name":"示例","remind_days":7}
    assert not family_lines("birthdays",[r],date(2025,1,1))
    assert "7天" in family_lines("birthdays",[r],date(2025,1,13))[0]
    assert "生日快乐" in family_lines("birthdays",[r],date(2025,1,20))[0]

def test_direct_date_entry():
    from daily_brief.dates import normalize_date
    import pytest
    assert normalize_date(" 2024/2/9 ") == "2024-02-09"
    assert normalize_date("2024-2-29") == "2024-02-29"
    for value in ("2023-02-29","2024/2-9","20240209","2024-13-1"):
        with pytest.raises(ValueError):
            normalize_date(value)

def test_names_without_automatic_icons():
    today=date(2025,1,1)
    plain={"name":"示例 A","date":"2000-01-01"}
    emoji={"name":"💍 示例 B","date":"2000-01-01"}
    legacy={**plain,"icon":"❤️"}
    for kind in ("anniversaries","birthdays","growth"):
        assert family_lines(kind,[plain],today)[0].startswith("示例 A ")
        assert family_lines(kind,[emoji],today)[0].startswith("💍 示例 B ")
        assert family_lines(kind,[legacy],today)==family_lines(kind,[plain],today)
    for mode in ("countdown","anniversary","both"):
        lines=family_lines("anniversaries",[{**plain,"mode":mode}],today)
        assert "今天是示例 A" in lines
        assert all("❤️" not in line for line in lines)
    upcoming={"name":"🎂 示例","date":"2000-01-20","remind_days":30}
    assert family_lines("birthdays",[upcoming],today)==["距离🎂 示例生日还有 19天"]

def test_native_records_preserve_order_and_values():
    from daily_brief.record_config import record_view, normalize_records
    previous=[{"id":"a","name":"示例甲","calendar":"solar","date":"2000-01-01","mode":"elapsed","enabled":True},
              {"id":"b","name":"💍 示例乙","calendar":"lunar","year":2024,"month":1,"day":1,"leap":False,"mode":"both","remind_days":7}]
    view=[record_view("anniversaries",r) for r in previous]
    assert all("id" not in r and "icon" not in r for r in view)
    result=normalize_records("anniversaries",list(reversed(view)),previous,date(2025,1,1))
    assert [r["id"] for r in result]==["b","a"]
    assert result[0]["calendar"]=="lunar" and result[0]["month"]==1 and result[0]["mode"]=="both"
    assert result[1]["date"]=="2000-01-01"
    assert normalize_records("anniversaries",[],previous,date(2025,1,1))==[]

def test_native_records_edit_add_and_delete():
    from daily_brief.record_config import record_view, normalize_records
    previous=[{"id":"a","name":"示例","date":"2000-01-01","age":True}]
    value=record_view("growth",previous[0])
    value["date"]="2000/2/3"
    result=normalize_records("growth",[value,{"name":"新增","date":"2024-2-29"}],previous,date(2025,1,1))
    assert result[0]["id"]=="a" and result[0]["date"]=="2000-02-03"
    assert result[1]["id"]!="a" and result[1]["date"]=="2024-02-29"

def test_native_records_validation():
    import pytest
    from daily_brief.record_config import normalize_records, RecordValidationError
    for kind,record in [
        ("growth",{"name":"示例","date":"2026-01-01"}),
        ("birthdays",{"name":"示例","date":"2023-02-29"}),
        ("anniversaries",{"name":"示例","date":"2024-13-01","calendar":"lunar"}),
        ("birthdays",{"name":"示例","date":"2000-01-01","remind_days":2.5}),
    ]:
        with pytest.raises(RecordValidationError) as exc:
            normalize_records(kind,[record],[],date(2025,1,1))
        assert exc.value.index==1

def test_native_modules_order_and_selection():
    import pytest
    from daily_brief.record_config import module_selection, normalize_modules
    from daily_brief.const import MODULES
    result=normalize_modules([{"module":"growth"},{"module":"date"}],MODULES)
    assert result["modules"]==["growth","date"]
    assert set(result["module_order"])==set(MODULES)
    assert module_selection(result)==[{"module":"growth"},{"module":"date"}]
    assert normalize_modules([],MODULES)["modules"]==[]
    for invalid in [[{"module":"weather"}]*2,[{"module":"unknown"}]]:
        with pytest.raises(ValueError):
            normalize_modules(invalid,MODULES)

def test_lunar_calendar_metadata():
    from daily_brief.calendar_ui import lunar_months
    months=lunar_months(2023,date(2023,3,22))
    assert len(months)==13
    leap=next(m for m in months if m["leap"])
    assert leap["month"]==2 and leap["past_days"]==1
    assert all(m["days"] in (29,30) for m in months)
    assert all(0 <= m["past_days"] <= m["days"] for m in months)
    assert len(lunar_months(2024,date(2025,1,1)))==12

def test_unified_settings_basic_and_weather():
    import pytest
    from daily_brief.settings_config import section_view, normalize_section
    from daily_brief.const import DEFAULTS
    basic=section_view("basic",DEFAULTS)
    assert normalize_section("basic",basic)["send_time"]=="07:27:00"
    with pytest.raises(ValueError):
        normalize_section("basic",{**basic,"catchup_until":"06:30"})
    weather=section_view("weather",DEFAULTS)
    assert normalize_section("weather",weather)["use_home"] is True
    with pytest.raises(ValueError):
        normalize_section("weather",{**weather,"use_home":False,"latitude":91,"longitude":0})
    assert normalize_section("weather",{**weather,"use_home":False,"latitude":0,"longitude":0})["latitude"]==0

def test_unified_fixed_modules_and_notification():
    import pytest
    from daily_brief.settings_config import section_view, normalize_section
    from daily_brief.const import DEFAULTS, MODULES
    order=list(reversed(MODULES))
    result=normalize_section("modules",{"module_order":order,"modules":["date","growth"]})
    assert result["modules"]==["growth","date"]
    assert result["module_order"]==order
    with pytest.raises(ValueError):
        normalize_section("modules",{"module_order":["date"],"modules":["date"]})
    current=section_view("notification",DEFAULTS)
    assert normalize_section("notification",current)=={"channel":"none"}
    configured={**current,"channel":"script","notification_action":"script.example","notification_data":{"level":"normal"}}
    assert normalize_section("notification",configured,lambda d,s:d=="script" and s=="example")["notification_data"]=={"level":"normal"}
    with pytest.raises(ValueError):
        normalize_section("notification",{**configured,"notification_action":"script.reload"},lambda d,s:True)
    with pytest.raises(ValueError):
        normalize_section("notification",{**configured,"message_field":"title"},lambda d,s:True)

def test_compact_weather_and_family_blocks():
    from daily_brief.formatter import render
    w={"place":"示例","current":{"condition":"rainy","text":"毛毛雨","temperature":12.4},
       "today":{"condition":"rainy","text":"毛毛雨","temperature":14.3,"templow":8.8,"daytime_probability":96},
       "previous":{"consistent":True,"temperature_max":28.9}}
    cfg={**DEFAULTS,"modules":["weather","alerts","advice","anniversaries","growth"],
         "anniversaries":[{"name":"A","date":"2024-01-01"}],
         "growth":[{"name":"B","date":"2024-01-01"}]}
    result=render(date(2025,1,1),w,cfg)
    assert "当前：毛毛雨 12.4℃\n今日：8.8～14.3℃" in result
    assert "低14.6℃\n出门带伞，注意添衣保暖。" in result
    assert "A 366天\nB 1岁" in result
    assert "毛毛雨" in render(date(2025,1,1),w,{**cfg,"weather_fields":["today"]})
    w["today"]["text"]="雨"
    assert "今日：雨 8.8～14.3℃" in render(date(2025,1,1),w,cfg)
    assert "带伞" not in render(date(2025,1,1),w,{**cfg,"modules":["alerts"]})
    assert "降水概率" not in render(date(2025,1,1),w,{**cfg,"modules":["advice"]})

def test_compact_render_respects_nonadjacent_order():
    cfg={**DEFAULTS,"modules":["growth","date","anniversaries"],
         "anniversaries":[{"name":"A","date":"2024-01-01"}],
         "growth":[{"name":"B","date":"2024-01-01"}]}
    assert render(date(2025,1,1),None,cfg)=="B 1岁\n\n1月1日 · 星期三\n\nA 366天"
