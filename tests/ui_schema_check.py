"""Validate native selector schemas against actual HA Core 2026.12."""
from custom_components.daily_brief.config_flow import record_selector, module_selector
from custom_components.daily_brief.record_config import record_view

def test_record_selector_contract():
    samples={
        "anniversaries":{"name":"示例","calendar":"lunar","year":2024,"month":1,"day":1},
        "birthdays":{"name":"示例","date":"2000-01-01"},
        "growth":{"name":"示例","date":"2000-01-01"},
    }
    for kind,sample in samples.items():
        control=record_selector(kind)
        schema=control.serialize()["selector"]["object"]
        assert schema["multiple"] is True and schema["label_field"]=="name"
        assert schema["description_field"]=="date"
        assert "icon" not in schema["fields"] and "id" not in schema["fields"]
        assert "text" in schema["fields"]["date"]["selector"]
        view=[record_view(kind,sample)]
        assert control(view)==view
        assert control([])==[]

def test_module_selector_contract():
    control=module_selector()
    assert control.serialize()["selector"]["object"]["multiple"] is True
    values=[{"module":"weather"},{"module":"date"}]
    assert control(values)==values

def test_panel_api_contract():
    from custom_components.daily_brief.panel import (
        ASSET, get_records, get_lunar_months, save_records, validate_record, revision,
    )
    assert ASSET.endswith(".js")
    assert [handler._ws_command for handler in (get_records, validate_record, save_records, get_lunar_months)] == [
        "daily_brief/records/get", "daily_brief/records/validate", "daily_brief/records/save", "daily_brief/calendar/lunar"
    ]
    assert revision([{"name": "A", "date": "2000-01-01"}]) == revision([{"date": "2000-01-01", "name": "A"}])
    assert revision([{"name": "A"}, {"name": "B"}]) != revision([{"name": "B"}, {"name": "A"}])

def test_unified_panel_commands():
    from custom_components.daily_brief.panel import save_settings, preview, manual_send
    assert [x._ws_command for x in (save_settings,preview,manual_send)]==[
        "daily_brief/settings/save","daily_brief/preview","daily_brief/send"]
