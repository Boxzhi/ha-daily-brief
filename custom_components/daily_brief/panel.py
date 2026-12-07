"""Admin-only configuration panel. No personal data in frontend resources."""
from hashlib import sha256
import json
from pathlib import Path
import probatio as vol
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import callback
from homeassistant.util import dt as dt_util
from .calendar_ui import lunar_months
from .const import DOMAIN, settings
from .record_config import RecordValidationError, normalize_record, normalize_records, record_view

PANEL_PATH = "daily-brief-config"
ASSET = "/daily_brief_assets/records-v014.js"
KINDS = ("anniversaries", "birthdays", "growth")

def revision(records):
    return sha256(json.dumps(records, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def entry_for(hass):
    entries = hass.config_entries.async_entries(DOMAIN)
    return entries[0] if len(entries) == 1 else None

def send_snapshot(hass, connection, msg, entry):
    cfg = settings(entry)
    connection.send_result(msg["id"], {
        "today": dt_util.now().date().isoformat(),
        "records": {kind: [record_view(kind, r) for r in cfg[kind]] for kind in KINDS},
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
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        connection.send_error(msg["id"], "invalid_record", "请检查名称、日期及提醒设置")
        return
    connection.send_result(msg["id"], record_view(msg["kind"], record))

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
    old = settings(entry)[kind]
    if revision(old) != msg["revision"]:
        connection.send_error(msg["id"], "conflict", "配置已在其他页面修改，请重新加载")
        return
    try:
        records = normalize_records(kind, msg["records"], old, dt_util.now().date())
    except RecordValidationError as exc:
        connection.send_error(msg["id"], "invalid_record", f"第 {exc.index} 条记录无效")
        return
    hass.config_entries.async_update_entry(entry, options={**entry.options, kind: records})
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

async def setup_panel(hass):
    await hass.http.async_register_static_paths([
        StaticPathConfig(ASSET, str(Path(__file__).parent / "frontend" / "records.js"), False)
    ])
    for handler in (get_records, validate_record, save_records, get_lunar_months):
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
