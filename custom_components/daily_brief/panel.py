"""Admin-only configuration panel. No personal data in frontend resources."""
from hashlib import sha256
import json
from pathlib import Path
import probatio as vol
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from .notification_catalog import discoverable_entity, blocked_action, check_route
from homeassistant.util import dt as dt_util
from .calendar_ui import lunar_months
from .const import DOMAIN, settings, DEFAULTS
from .geocoding import normalize_results, RESULT_COUNT
from .profiles import migrate, normalize_audience, normalize_collection, collection_changes
from .settings_config import section_view, flag
from .record_config import RecordValidationError, normalize_record, normalize_records, record_view

PANEL_PATH = "daily-brief-config"
ASSET = "/daily_brief_assets/records-v023.js"
KINDS = ("anniversaries", "birthdays", "growth")

def revision(records):
    return sha256(json.dumps(records, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def entry_for(hass):
    entries = hass.config_entries.async_entries(DOMAIN)
    return entries[0] if len(entries) == 1 else None

def current(entry):
    return migrate(settings(entry))

def panel_record(kind, record):
    return {**record_view(kind, record), "id":record.get("id",""),
            "audience":record.get("audience","none"),"recipient_ids":record.get("recipient_ids",[])}

def global_view(cfg):
    return {"global_auto":cfg["global_auto"],"history_days":cfg["history_days"],
            "default_profile_id":cfg["default_profile_id"]}

def config_revision(cfg):
    return revision(cfg)

def send_snapshot(hass, connection, msg, entry):
    cfg = current(entry)
    views={"basic":global_view(cfg)}
    runtime=hass.data.get(DOMAIN,{}).get(entry.entry_id)

    registry=er.async_get(hass)
    notification_entities=[]
    for entity in registry.entities.values():
        if entity.disabled_by is not None or not discoverable_entity(entity.entity_id,entity.platform):
            continue
        state=hass.states.get(entity.entity_id)
        if state is not None:
            notification_entities.append({"entity_id":entity.entity_id,"platform":entity.platform,
                "name":state.attributes.get("friendly_name") or entity.name or entity.original_name or entity.entity_id})
    connection.send_result(msg["id"], {
        "notification_entities":sorted(notification_entities,key=lambda r:(r["name"].casefold(),r["entity_id"])),
        "today": dt_util.now().date().isoformat(),
        "settings": views,
        "profile_defaults":{**section_view("basic",DEFAULTS),**section_view("modules",DEFAULTS),"weather_fields":DEFAULTS["weather_fields"]},
        "settings_revisions": {section: revision(value) for section,value in views.items()},
        "collections": {kind:cfg[kind] for kind in ("recipients","profiles")},
        "config_revision":config_revision(cfg),
        "default_profile_id":cfg["default_profile_id"],
        "history":list(reversed(runtime.meta.get("history",[]))) if runtime else [],
        "time_zone": hass.config.time_zone,
        "notification_actions": {domain: sorted(f"{domain}.{service}" for service in hass.services.async_services().get(domain, {}) if not blocked_action(f"{domain}.{service}")) for domain in ("notify","script")},
        "records": {kind: [panel_record(kind, r) for r in cfg[kind]] for kind in KINDS},
        "revisions": {kind: revision(cfg[kind]) for kind in KINDS},
    })

@websocket_api.websocket_command({"type": "daily_brief/records/get"})
@websocket_api.require_admin
@callback
def get_records(hass, connection, msg):
    entry = entry_for(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Daily Brief is not configured")
        return
    send_snapshot(hass, connection, msg, entry)

@websocket_api.websocket_command({"type": "daily_brief/records/validate", vol.Required("kind"): vol.In(KINDS), vol.Required("record"): dict})
@websocket_api.require_admin
@callback
def validate_record(hass, connection, msg):
    if entry_for(hass) is None:
        connection.send_error(msg["id"], "not_found", "Daily Brief is not configured")
        return
    try:
        record = normalize_record(msg["kind"], msg["record"], dt_util.now().date())
        cfg=current(entry_for(hass))
        record.update(normalize_audience(msg["record"],{r["id"] for r in cfg["recipients"]}))
        record["id"]=msg["record"].get("id","")
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        connection.send_error(msg["id"], "invalid_record", "请检查名称、日期及提醒设置")
        return
    connection.send_result(msg["id"], panel_record(msg["kind"], record))

@websocket_api.websocket_command({"type": "daily_brief/records/save", vol.Required("kind"): vol.In(KINDS),
    vol.Required("revision"): str, vol.Required("records"): [dict]})
@websocket_api.require_admin
@callback
def save_records(hass, connection, msg):
    entry = entry_for(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Daily Brief is not configured")
        return
    kind = msg["kind"]
    cfg=current(entry)
    old = cfg[kind]
    if revision(old) != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "配置已在其他页面修改，请重新加载")
        return
    try:
        records = normalize_records(kind, msg["records"], old, dt_util.now().date())
        ids={r["id"] for r in cfg["recipients"]}
        known={r.get("id") for r in old if r.get("id")}
        from uuid import uuid4
        used=set()
        for value,record in zip(msg["records"],records):
            ident=value.get("id")
            if ident and (ident not in known or ident in used):
                raise ValueError("Invalid record ID")
            record["id"]=ident or uuid4().hex
            used.add(record["id"])
            record.update(normalize_audience(value,ids))
    except RecordValidationError as exc:
        connection.send_error(msg["id"], "invalid_record", f"第 {exc.index} 条记录无效")
        return
    except (ValueError,TypeError,KeyError):
        connection.send_error(msg["id"],"invalid_record","接收范围或记录标识无效")
        return
    hass.config_entries.async_update_entry(entry, options={**cfg, kind: records})
    send_snapshot(hass, connection, msg, entry)

@websocket_api.websocket_command({"type": "daily_brief/calendar/lunar", vol.Required("year"): vol.All(int, vol.Range(min=1900, max=2099))})
@websocket_api.require_admin
@websocket_api.async_response
async def get_lunar_months(hass, connection, msg):
    if entry_for(hass) is None:
        connection.send_error(msg["id"], "not_found", "Daily Brief is not configured")
        return
    months = await hass.async_add_executor_job(lunar_months, msg["year"], dt_util.now().date())
    connection.send_result(msg["id"], months)

@websocket_api.websocket_command({"type": "daily_brief/settings/save", vol.Required("section"): vol.In(("basic",)),
    vol.Required("revision"): str, vol.Required("settings"): dict})
@websocket_api.require_admin
@callback
def save_settings(hass, connection, msg):
    entry = entry_for(hass)
    if entry is None:
        connection.send_error(msg["id"], "not_found", "Daily Brief is not configured")
        return
    section = msg["section"]
    cfg=current(entry)
    view=global_view(cfg)
    if revision(view) != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "配置已在其他页面修改，请重新加载")
        return
    try:
        data=msg["settings"]
        if set(data)!=set(global_view(cfg)):
            raise ValueError("配置字段无效")
        days=data["history_days"]
        if isinstance(days,bool) or not isinstance(days,int) or not 1<=days<=365:
            raise ValueError("历史保留天数必须为1至365")
        default=data["default_profile_id"]
        if default not in {p["id"] for p in cfg["profiles"]} and (default or cfg["profiles"]):
            raise ValueError("默认方案无效")
        values=dict(global_auto=flag(data,"global_auto"),history_days=days,default_profile_id=default)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        connection.send_error(msg["id"], "invalid_settings", str(exc) if isinstance(exc, ValueError) else "配置无效")
        return
    hass.config_entries.async_update_entry(entry, options={**cfg, **values})
    send_snapshot(hass, connection, msg, entry)

def validate_routes(hass,kind,items,cfg):
    if kind!="recipients":
        return
    old={r["id"]:r for r in cfg["recipients"]}
    registry=er.async_get(hass)
    for r in items:
        check_route(r,old.get(r["id"],{}),registry,hass.services.has_service)

@websocket_api.websocket_command({"type":"daily_brief/collections/validate",vol.Required("kind"):vol.In(("recipients","profiles")),
    vol.Required("revision"):str,vol.Required("items"):[dict]})
@websocket_api.require_admin
@callback
def validate_collection(hass,connection,msg):
    entry=entry_for(hass)
    if entry is None:
        connection.send_error(msg["id"],"not_found","Daily Brief is not configured")
        return
    cfg=current(entry)
    if config_revision(cfg)!=msg["revision"]:
        connection.send_error(msg["id"],"conflict","配置已修改，请重新加载")
        return
    try:
        normalized=normalize_collection(msg["kind"],msg["items"],cfg,hass.services.has_service)
        validate_routes(hass,msg["kind"],normalized,cfg)
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        connection.send_error(msg["id"],"invalid_settings",str(exc) if isinstance(exc,ValueError) else "配置无效")
        return
    connection.send_result(msg["id"],{"valid":True})

@websocket_api.websocket_command({"type":"daily_brief/collections/save",vol.Required("kind"):vol.In(("recipients","profiles")),
    vol.Required("revision"):str,vol.Required("items"):[dict]})
@websocket_api.require_admin
@callback
def save_collection(hass,connection,msg):
    entry=entry_for(hass)
    if entry is None:
        connection.send_error(msg["id"],"not_found","Daily Brief is not configured")
        return
    cfg=current(entry)
    if config_revision(cfg)!=msg["revision"]:
        connection.send_error(msg["id"],"conflict","配置已修改，请重新加载")
        return
    try:
        result=normalize_collection(msg["kind"],msg["items"],cfg,hass.services.has_service)
        validate_routes(hass,msg["kind"],result,cfg)
        changes=collection_changes(msg["kind"],result,cfg)
    except (ValueError,TypeError,KeyError,OverflowError) as exc:
        connection.send_error(msg["id"],"invalid_settings",str(exc) if isinstance(exc,ValueError) else "配置无效")
        return
    hass.config_entries.async_update_entry(entry,options={**cfg,**changes})
    send_snapshot(hass,connection,msg,entry)

@websocket_api.websocket_command({"type": "daily_brief/preview",vol.Optional("profile_id"):str,vol.Optional("recipient_id"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def preview(hass, connection, msg):
    entry = entry_for(hass)
    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id) if entry else None
    if runtime is None:
        connection.send_error(msg["id"], "not_loaded", "Daily Brief 尚未加载")
        return
    try:
        result = await runtime.preview(msg.get("profile_id"),msg.get("recipient_id"))
    except Exception:
        connection.send_error(msg["id"], "preview_failed", "生成预览失败")
        return
    connection.send_result(msg["id"], result)

@websocket_api.websocket_command({"type": "daily_brief/send", vol.Required("confirmed"): bool,vol.Optional("profile_id"):str,vol.Optional("recipient_id"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def manual_send(hass, connection, msg):
    if not msg["confirmed"]:
        connection.send_error(msg["id"], "confirmation_required", "请确认发送")
        return
    entry = entry_for(hass)
    runtime = hass.data.get(DOMAIN, {}).get(entry.entry_id) if entry else None
    if runtime is None:
        connection.send_error(msg["id"], "not_loaded", "Daily Brief 尚未加载")
        return
    try:
        result=await runtime.send(profile_id=msg.get("profile_id"),recipient_id=msg.get("recipient_id"))
    except Exception:
        connection.send_error(msg["id"], "send_failed", "发送失败或结果不确定，请先核实接收端")
        return
    connection.send_result(msg["id"], result)

@websocket_api.websocket_command({"type":"daily_brief/weather/search",vol.Required("query"):str})
@websocket_api.require_admin
@websocket_api.async_response
async def weather_search(hass,connection,msg):
    query=msg["query"].strip()
    if len(query)<2 or len(query)>80:
        connection.send_error(msg["id"],"invalid_query","请输入有效地点")
        return
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    from .weather import request
    data=await request(async_get_clientsession(hass),"https://geocoding-api.open-meteo.com/v1/search",
                       {"name":query,"count":RESULT_COUNT,"language":"zh","format":"json"})
    if not data:
        connection.send_error(msg["id"],"search_failed","地点搜索服务暂不可用，请稍后重试")
        return
    connection.send_result(msg["id"],normalize_results(data))

async def setup_panel(hass):
    await hass.http.async_register_static_paths([
        StaticPathConfig(ASSET, str(Path(__file__).parent / "frontend" / "records.js"), False)
    ])
    for handler in (get_records, validate_record, save_records, get_lunar_months, save_settings, validate_collection, save_collection, weather_search, preview, manual_send):
        websocket_api.async_register_command(hass, handler)

@callback
def register_panel(hass):
    if frontend.async_panel_exists(hass, PANEL_PATH):
        return
    frontend.async_register_built_in_panel(hass, component_name="custom",
        sidebar_title="Daily Brief", frontend_url_path=PANEL_PATH, require_admin=True,
        config_panel_domain=DOMAIN, show_in_sidebar=False,
        config={"_panel_custom": {"name": "daily-brief-records", "module_url": ASSET,
            "embed_iframe": False, "trust_external": False, "handle_safe_area": False}})

@callback
def remove_panel(hass):
    frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False)
