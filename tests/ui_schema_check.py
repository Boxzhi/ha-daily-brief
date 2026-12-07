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
