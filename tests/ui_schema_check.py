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

def test_profile_panel_api_contract():
    from custom_components.daily_brief.panel import save_collection, weather_search
    assert save_collection._ws_command=="daily_brief/collections/save"
    assert weather_search._ws_command=="daily_brief/weather/search"

def test_runtime_dispatch_isolation():
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, patch
    from custom_components.daily_brief.runtime import BriefRuntime
    from custom_components.daily_brief.profiles import migrate
    from custom_components.daily_brief.const import DEFAULTS
    async def run():
        cfg=migrate(DEFAULTS)
        profile=cfg["profiles"][0]
        profile["recipient_ids"]=["a","b"]
        profile["modules"]=["birthdays"]
        cfg["recipients"]=[dict(id=i,name=i,enabled=True,channel="script",notification_action="script.example",
              target_field="recipient",target_value=i,event_key_field="event_key",ttl_field="ttl_seconds") for i in ("a","b")]
        cfg["birthdays"]=[dict(name="Only B",date="2000-01-01",remind_days=365,audience="selected",recipient_ids=["b"]),
                          dict(name="Only A",date="2000-01-01",remind_days=365,audience="selected",recipient_ids=["a"])]
        entry=SimpleNamespace(entry_id="test",data={},options=cfg)
        calls=[]
        async def invoke(domain,service,data,**kw):
            calls.append(data)
            if data["recipient"]=="a": raise RuntimeError("uncertain")
        hass=SimpleNamespace(services=SimpleNamespace(has_service=lambda *a:True,async_call=invoke))
        from datetime import datetime, timedelta, timezone
        now=datetime(2026,12,9,7,27,tzinfo=timezone(timedelta(hours=8)))
        with patch("custom_components.daily_brief.runtime.Store") as storage, patch("custom_components.daily_brief.runtime.async_dispatcher_send"), patch("custom_components.daily_brief.runtime.dt_util.now",return_value=now-timedelta(minutes=1)) as clock:
            storage.return_value.async_load=AsyncMock(return_value={})
            storage.return_value.async_save=AsyncMock()
            runtime=BriefRuntime(hass,entry)
            await runtime.load()
            clock.return_value=now
            result=await runtime.send(automatic=True)
            assert result["status"]=="partial"
            assert len(calls)==2
            assert "Only A" in calls[0]["message"] and "Only B" not in calls[0]["message"]
            assert "Only B" in calls[1]["message"] and "Only A" not in calls[1]["message"]
            assert calls[0]["event_key"]!=calls[1]["event_key"]
            assert {r["recipient_id"]:r["status"] for r in runtime.meta["history"]}=={"a":"delivery_unknown","b":"dispatched"}
            await runtime.send(automatic=True)
            assert len(calls)==2
    asyncio.run(run())

def test_simplified_settings_contract():
    from custom_components.daily_brief.panel import validate_collection, global_view
    from custom_components.daily_brief.profiles import migrate
    from custom_components.daily_brief.const import DEFAULTS
    assert validate_collection._ws_command=="daily_brief/collections/validate"
    assert set(global_view(migrate(DEFAULTS)))=={"global_auto","history_days","default_profile_id"}


def test_preview_snapshot_recipient_and_config_guards():
    from copy import deepcopy
    from time import monotonic
    from types import SimpleNamespace
    from homeassistant.exceptions import HomeAssistantError
    from homeassistant.util import dt as dt_util
    from custom_components.daily_brief.runtime import BriefRuntime
    import pytest
    runtime=object.__new__(BriefRuntime)
    cfg={"profiles":[{"id":"p"}]}
    brief={"profile_id":"p","recipient_id":"a","title":"每日早报","message":"原始天气","preview_text":"【每日早报】\n\n原始天气"}
    runtime._previews={"valid":(monotonic(),deepcopy(cfg),dt_util.now().date(),deepcopy(brief))}
    assert runtime.consume_preview("valid",cfg,{"id":"p"},[{"id":"a"}])==brief
    with pytest.raises(HomeAssistantError):
        runtime.consume_preview("valid",cfg,{"id":"p"},[{"id":"a"}])
    runtime._previews["wrong"]=(monotonic(),deepcopy(cfg),dt_util.now().date(),deepcopy(brief))
    with pytest.raises(HomeAssistantError):
        runtime.consume_preview("wrong",cfg,{"id":"p"},[{"id":"b"}])
    runtime._previews["expired"]=(monotonic()-601,deepcopy(cfg),dt_util.now().date(),deepcopy(brief))
    with pytest.raises(HomeAssistantError):
        runtime.consume_preview("expired",cfg,{"id":"p"},[{"id":"a"}])


def test_independent_runtime_schedule_and_snapshot():
    import asyncio
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock,patch
    from custom_components.daily_brief.runtime import BriefRuntime
    from custom_components.daily_brief.profiles import migrate
    from custom_components.daily_brief.const import DEFAULTS
    from homeassistant.exceptions import HomeAssistantError
    import pytest
    async def run():
        cfg=migrate(DEFAULTS)
        profile=cfg["profiles"][0]
        profile.update(recipient_ids=["a","b"],modules=["custom"],custom_text="共用",recipient_overrides={
            "b":{"send_time":"08:00:00","catchup_until":"10:30:00","title":"","custom_text":"独立"}})
        cfg["recipients"]=[dict(id=i,name=i,enabled=True,channel="script",notification_action="script.example",
            target_field="recipient",target_value=i,event_key_field="event_key",ttl_field="ttl_seconds") for i in ("a","b")]
        entry=SimpleNamespace(entry_id="test",data={},options=cfg)
        calls=[]
        async def invoke(domain,service,data,**kw): calls.append(dict(data))
        hass=SimpleNamespace(services=SimpleNamespace(has_service=lambda *a:True,async_call=invoke))
        first=datetime(2026,12,9,7,27,tzinfo=timezone(timedelta(hours=8)))
        with patch("custom_components.daily_brief.runtime.Store") as storage,patch("custom_components.daily_brief.runtime.async_dispatcher_send"),patch("custom_components.daily_brief.runtime.dt_util.now",return_value=first-timedelta(minutes=1)) as clock:
            storage.return_value.async_load=AsyncMock(return_value={})
            storage.return_value.async_save=AsyncMock()
            runtime=BriefRuntime(hass,entry)
            await runtime.load()
            clock.return_value=first
            await runtime.tick()
            assert [c["recipient"] for c in calls]==["a"]
            await runtime.tick()
            assert len(calls)==1
            clock.return_value=first+timedelta(minutes=33)
            await runtime.tick()
            assert [c["recipient"] for c in calls]==["a","b"]
            assert calls[1]["title"]=="" and calls[1]["message"]=="独立"
            assert calls[0]["event_key"]!=calls[1]["event_key"]
            assert calls[1]["ttl_seconds"]>calls[0]["ttl_seconds"]-300
            preview=await runtime.preview(profile["id"],"b")
            await runtime.send(profile_id=profile["id"],recipient_id="b",preview_id=preview["preview_id"])
            assert calls[-1]["message"]==preview["message"]
            with pytest.raises(HomeAssistantError):
                await runtime.send(profile_id=profile["id"],recipient_id="b",preview_id=preview["preview_id"])
            await runtime.tick()
            assert len(calls)==3
            # Simulate an edit to a newly elapsed time and reload.
            profile["recipient_overrides"]["b"]["send_time"]="07:45:00"
            runtime.sync_schedules(runtime.cfg,clock.return_value)
            assert runtime.meta["schedule_seen"][runtime.key(profile["id"],"b","schedule")]["since"]==clock.return_value.isoformat()
    asyncio.run(run())


def test_slow_task_does_not_block_other_and_cancelled_can_retry():
    import asyncio
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock,patch
    from custom_components.daily_brief.runtime import BriefRuntime
    from custom_components.daily_brief.profiles import migrate
    from custom_components.daily_brief.const import DEFAULTS
    async def run():
        cfg=migrate(DEFAULTS)
        profile=cfg["profiles"][0]
        profile.update(recipient_ids=["a","b"],modules=["custom"],custom_text="测试")
        cfg["recipients"]=[dict(id=i,name=i,enabled=True,channel="script",notification_action="script.example",
            target_field="recipient",target_value=i,event_key_field="event_key",ttl_field="ttl_seconds") for i in ("a","b")]
        entry=SimpleNamespace(entry_id="test",data={},options=cfg)
        calls=[]
        gate=asyncio.Event()
        b_sent=asyncio.Event()
        async def invoke(domain,service,data,**kw):
            calls.append(data["recipient"])
            if data["recipient"]=="a": await gate.wait()
            else: b_sent.set()
        hass=SimpleNamespace(services=SimpleNamespace(has_service=lambda *a:True,async_call=invoke))
        first=datetime(2026,12,9,7,27,tzinfo=timezone(timedelta(hours=8)))
        with patch("custom_components.daily_brief.runtime.Store") as storage,patch("custom_components.daily_brief.runtime.async_dispatcher_send"),patch("custom_components.daily_brief.runtime.dt_util.now",return_value=first-timedelta(minutes=1)) as clock:
            storage.return_value.async_load=AsyncMock(return_value={})
            storage.return_value.async_save=AsyncMock()
            runtime=BriefRuntime(hass,entry)
            await runtime.load()
            clock.return_value=first
            running=asyncio.create_task(runtime.tick())
            try:
                await asyncio.wait_for(b_sent.wait(),2)
                assert set(calls)=={"a","b"}
                await runtime.tick()
                assert len(calls)==2
            finally:
                gate.set()
                await running
            key=runtime.key(profile["id"],"b",first.date().isoformat())
            runtime.meta["attempts"][key]="cancelled"
            clock.return_value=first+timedelta(minutes=5)
            await runtime.tick()
            assert calls.count("b")==2
    asyncio.run(run())

def test_dispatch_rechecks_clock_and_empty_message_skips():
    import asyncio
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock,patch
    from custom_components.daily_brief.runtime import BriefRuntime
    from custom_components.daily_brief.profiles import migrate
    from custom_components.daily_brief.const import DEFAULTS
    async def run():
        cfg=migrate(DEFAULTS)
        profile=cfg["profiles"][0]
        profile.update(recipient_ids=["a"],modules=["birthdays"],catchup=False)
        cfg["recipients"]=[dict(id="a",name="a",enabled=True,channel="script",notification_action="script.example",target_field="recipient",target_value="a")]
        entry=SimpleNamespace(entry_id="test",data={},options=cfg)
        hass=SimpleNamespace(services=SimpleNamespace(has_service=lambda *a:True,async_call=AsyncMock()))
        first=datetime(2026,12,9,7,27,tzinfo=timezone(timedelta(hours=8)))
        with patch("custom_components.daily_brief.runtime.Store") as storage,patch("custom_components.daily_brief.runtime.async_dispatcher_send"),patch("custom_components.daily_brief.runtime.dt_util.now",return_value=first-timedelta(minutes=1)) as clock:
            storage.return_value.async_load=AsyncMock(return_value={})
            storage.return_value.async_save=AsyncMock()
            runtime=BriefRuntime(hass,entry)
            await runtime.load()
            clock.return_value=first+timedelta(minutes=8)
            await runtime.send(automatic=True,profile_id=profile["id"],recipient_id="a",trigger_at=first)
            assert not runtime.meta["history"]
            clock.return_value=first
            await runtime.tick()
            assert runtime.meta["history"][-1]["status"]=="skipped_empty"
            await runtime.tick()
            assert len(runtime.meta["history"])==1
            hass.services.async_call.assert_not_awaited()
    asyncio.run(run())


def test_persisted_cancel_before_transport_and_ttl_recheck():
    import asyncio
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock,patch
    from custom_components.daily_brief.runtime import BriefRuntime
    from custom_components.daily_brief.profiles import migrate
    from custom_components.daily_brief.const import DEFAULTS
    async def run():
        cfg=migrate(DEFAULTS)
        profile=cfg["profiles"][0]
        profile.update(recipient_ids=["a"],modules=["custom"],custom_text="测试",catchup_until="07:30:00")
        cfg["recipients"]=[dict(id="a",name="a",enabled=True,channel="script",notification_action="script.example",target_field="recipient",target_value="a",ttl_field="ttl_seconds")]
        entry=SimpleNamespace(entry_id="test",data={},options=cfg)
        hass=SimpleNamespace(services=SimpleNamespace(has_service=lambda *a:True,async_call=AsyncMock()))
        first=datetime(2026,12,9,7,27,tzinfo=timezone(timedelta(hours=8)))
        with patch("custom_components.daily_brief.runtime.Store") as storage,patch("custom_components.daily_brief.runtime.async_dispatcher_send"),patch("custom_components.daily_brief.runtime.dt_util.now",return_value=first-timedelta(minutes=1)) as clock:
            storage.return_value.async_load=AsyncMock(return_value={})
            storage.return_value.async_save=AsyncMock()
            runtime=BriefRuntime(hass,entry)
            await runtime.load()
            key=runtime.key(profile["id"],"a",first.date().isoformat())
            async def save(meta):
                if meta["attempts"].get(key)=="sending": runtime.closing=True
            storage.return_value.async_save.side_effect=save
            clock.return_value=first
            await runtime.tick()
            assert runtime.meta["attempts"][key]=="cancelled"
            hass.services.async_call.assert_not_awaited()
            runtime.closing=False
            async def delay(meta):
                if meta["attempts"].get(key)=="sending":
                    clock.return_value=first+timedelta(minutes=2,seconds=30)
            storage.return_value.async_save.side_effect=delay
            await runtime.tick()
            assert hass.services.async_call.await_args.args[2]["ttl_seconds"]==30
            assert runtime.meta["attempts"][key]=="dispatched"
    asyncio.run(run())
