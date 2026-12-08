"""Multi-recipient privacy and migration regression tests."""
import sys
import types
from pathlib import Path
from datetime import date
import pytest
package=types.ModuleType("daily_brief")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from daily_brief.const import DEFAULTS
from daily_brief.profiles import (migrate, allowed_record, recipient_config, normalize_audience,
    collection_changes, normalize_recipient, targets_for, LEGACY)
from daily_brief.formatter import render

def test_legacy_preserves_one_route_and_restricts_records():
    cfg=migrate({**DEFAULTS,"channel":"script","notification_action":"script.example","birthdays":[{"name":"A","date":"2000-01-01"}]})
    assert cfg["recipients"][0]["legacy"] and cfg["recipients"][0]["id"]==LEGACY
    assert allowed_record(cfg["birthdays"][0],LEGACY)
    assert not allowed_record(cfg["birthdays"][0],"new")
    assert migrate(cfg)==cfg

def test_private_records_are_filtered_before_render():
    cfg=migrate(DEFAULTS)
    cfg["birthdays"]=[{"name":"A","date":"2000-01-01","audience":"selected","recipient_ids":["b"]},
                      {"name":"B","date":"2000-01-01","audience":"selected","recipient_ids":["a"]},
                      {"name":"C","date":"2000-01-01","audience":"all"},
                      {"name":"D","date":"2000-01-01","audience":"none"}]
    profile=cfg["profiles"][0]
    for ident,expected,hidden in [("a","B","A"),("b","A","B")]:
        filtered=recipient_config(cfg,profile,{"id":ident})
        assert [r["name"] for r in filtered["birthdays"]]==[expected,"C"]
        message=render(date(2025,1,1),None,filtered)
        assert expected in message and hidden not in message and "D" not in message

def test_remove_last_target_never_broadcasts():
    cfg=migrate({**DEFAULTS,"channel":"script","notification_action":"script.example","growth":[{"name":"A","date":"2000-01-01"}]})
    result=collection_changes("recipients",[],cfg)
    assert result["growth"][0]["audience"]=="none"
    assert result["profiles"][0]["recipient_ids"]==[]
    assert not allowed_record(result["growth"][0],"new")

def test_blank_or_unknown_audience_rejected():
    assert normalize_audience({"audience":"selected","recipient_ids":[]},{"a"})=={"audience":"none","recipient_ids":[]}
    with pytest.raises(ValueError):
        normalize_audience({"audience":"selected","recipient_ids":["bad"]},{"a"})

def test_routing_requires_target_or_dedicated_action():
    base=dict(name="A",enabled=True,location_mode="home",channel="script",notification_action="script.example",message_field="message",title_field="title",notification_data={})
    with pytest.raises(ValueError):
        normalize_recipient(base,{},lambda *args:True)
    with pytest.raises(ValueError):
        normalize_recipient({**base,"target_field":"recipient","target_value":" "},{},lambda *args:True)
    value=normalize_recipient({**base,"target_field":"recipient","target_value":"example","event_key_field":"event_key","ttl_field":"ttl_seconds"},{},lambda *args:True)
    assert value["target_value"]=="example" and not value["legacy"]
