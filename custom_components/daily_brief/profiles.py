"""Multi-recipient configuration, routing and migration. No HA dependencies."""
from copy import deepcopy
from uuid import uuid4
from .const import MODULES, WEATHER_FIELDS
from .settings_config import section_view, normalize_section, flag, text, members, coordinate
from .schedule import migrate_profile, effective_profile, normalize_content, normalize_overrides, validity

KINDS = ("anniversaries", "birthdays", "growth")
WEATHER_CACHE_MINUTES = 15
LOCATION_MAX_MINUTES = 120
LEGACY = "legacy-recipient"
DEFAULT_PROFILE = "default-profile"

def migrate_locations(cfg):
    """Materialize inherited locations before removing global location configuration."""
    result = deepcopy(cfg)
    for r in result.get("recipients", []):
        mode = "home" if cfg.get("use_home", True) else "custom"
        if r.get("location_mode", "default") == "default":
            r["location_mode"] = mode
            r["place"] = r.get("place") or cfg.get("place", "")
            if mode == "custom":
                r["latitude"], r["longitude"] = cfg.get("latitude"), cfg.get("longitude")
        if r.get("fallback_mode", "default") == "default":
            r["fallback_mode"] = mode
            if r.get("location_mode") == "entity":
                r["fallback_place"] = r.get("place") or cfg.get("place", "")
                if mode == "custom":
                    r["latitude"], r["longitude"] = cfg.get("latitude"), cfg.get("longitude")
    for key in ("use_home","latitude","longitude","place","weather_cache_minutes","location_max_minutes"):
        result.pop(key,None)
    result["profiles"]=[migrate_profile(p) for p in result.get("profiles",[])]
    return result

def migrate(cfg):
    """Preserve the original route as one explicitly labeled legacy target."""
    if "recipients" in cfg and "profiles" in cfg:
        return migrate_locations(cfg)
    result = deepcopy(cfg)
    notice = section_view("notification", cfg)
    recipients = []
    if notice["channel"] != "none":
        recipients.append(dict(id=LEGACY, name="原通知目标（可能为群发）", enabled=True,
            location_mode="default", fallback_mode="default", location_entity="", place="",
            latitude=None, longitude=None, legacy=True, **notice))
    result["recipients"] = recipients
    result["profiles"] = [dict(id=DEFAULT_PROFILE, name=cfg["title"], enabled=True,
        recipient_ids=[r["id"] for r in recipients], **section_view("basic", cfg),
        **section_view("modules", cfg), weather_fields=list(cfg["weather_fields"]))]
    result["default_profile_id"] = DEFAULT_PROFILE
    result["global_auto"] = cfg["auto"]
    result["history_days"] = 30
    for kind in KINDS:
        result[kind] = [dict(r, audience="selected" if recipients else "none",
            recipient_ids=[x["id"] for x in recipients]) for r in cfg[kind]]
    return migrate_locations(result)

def allowed_record(record, recipient_id):
    mode = record.get("audience", "none")
    return mode == "all" or (mode == "selected" and recipient_id in record.get("recipient_ids", []))

def recipient_config(cfg, profile, recipient):
    """Render only records explicitly eligible for this delivery."""
    effective=effective_profile(profile,recipient["id"])
    result = {**cfg, **recipient, **effective}
    for kind in KINDS:
        result[kind] = [r for r in cfg[kind] if allowed_record(r, recipient["id"])]
    return result

def targets_for(cfg, profile, recipient_id=None):
    selected = set(profile["recipient_ids"])
    return [r for r in cfg["recipients"] if r["id"] in selected and r["enabled"]
            and (recipient_id is None or r["id"] == recipient_id)]

def profile_for(cfg, profile_id=None):
    return next((p for p in cfg["profiles"] if p["id"] == (profile_id or cfg["default_profile_id"])), None)

def normalize_audience(data, ids, *, previous=None):
    mode = data.get("audience", (previous or {}).get("audience", "none"))
    if mode not in ("all", "selected", "none"):
        raise ValueError("接收范围无效")
    selected = members({"ids":data.get("recipient_ids",(previous or {}).get("recipient_ids", []))}, "ids", ids)
    return {"audience":mode if mode != "selected" or selected else "none",
            "recipient_ids":selected if mode=="selected" else []}

def _identity(value, existing):
    ident = value.get("id")
    if ident is None or ident == "":
        return uuid4().hex
    if not isinstance(ident,str) or ident not in existing:
        raise ValueError("记录标识无效")
    return ident

def _name(value):
    name = text(value, "name", 80)
    if not name:
        raise ValueError("请输入名称")
    return name

def normalize_recipient(value, existing, has_service):
    ident = _identity(value, existing)
    old = existing.get(ident, {})
    name = _name(value)
    mode = value.get("location_mode")
    fallback = value.get("fallback_mode","home")
    if mode not in ("home","custom","entity") or fallback not in ("home","custom","none"):
        raise ValueError("位置模式无效")
    lat, lon = coordinate(value,"latitude",90), coordinate(value,"longitude",180)
    if (mode=="custom" or mode=="entity" and fallback=="custom") and (lat is None or lon is None):
        raise ValueError("请填写有效经纬度")
    entity = text({"location_entity":value.get("location_entity","")},"location_entity")
    if mode=="entity" and not entity.startswith(("person.","device_tracker.")):
        raise ValueError("请选择位置实体")
    notification = normalize_section("notification", section_view("notification",value), has_service)
    if notification["channel"]=="none" and value.get("enabled"):
        raise ValueError("请配置通知渠道")
    legacy = old.get("legacy",False)
    target_field = text({"target_field":value.get("target_field","")},"target_field",80)
    target_value = text({"target_value":value.get("target_value","")},"target_value",512)
    key_field = text({"event_key_field":value.get("event_key_field","")},"event_key_field",80)
    ttl_field = text({"ttl_field":value.get("ttl_field","")},"ttl_field",80)
    dedicated = value.get("dedicated",False)
    if not isinstance(dedicated,bool):
        raise ValueError("通知目标设置无效")
    if not legacy and notification["channel"]=="entity" and len(notification["notify_entities"])!=1:
        raise ValueError("每位接收人只允许绑定一个通知实体")
    if notification["channel"] in ("script","action"):
        if bool(target_field)!=bool(target_value):
            raise ValueError("定向参数及目标不能为空")
        if not legacy and not target_field and not dedicated:
            raise ValueError("请配置定向参数或确认该动作仅发送给此人")
        used = [x for x in (notification.get("message_field"),notification.get("title_field"),target_field,key_field,ttl_field) if x]
        if len(set(used))!=len(used) or any(x in notification.get("notification_data",{}) for x in (target_field,key_field,ttl_field) if x):
            raise ValueError("通知参数不能重复")
        # Explicitly scoped shared scripts must never silently fall back to broadcast.
        if not legacy and not target_field and "recipient" in notification.get("notification_data",{}):
            if not str(notification["notification_data"]["recipient"] or "").strip():
                raise ValueError("指定接收目标不能为空")
    if legacy and target_field:
        # Never silently transform the existing group identity into a personal identity.
        raise ValueError("请新增独立接收人，再停用原群发目标")
    return dict(id=ident,name=name,enabled=flag(value,"enabled"),legacy=legacy,
        location_mode=mode,fallback_mode=fallback,latitude=lat,longitude=lon,
        location_entity=entity,place=text({"place":value.get("place","")},"place"),
        fallback_place=text({"fallback_place":value.get("fallback_place",value.get("place",""))},"fallback_place"),
        place_label=text({"place_label":value.get("place_label","")},"place_label",512),
        fallback_place_label=text({"fallback_place_label":value.get("fallback_place_label","")},"fallback_place_label",512),
        target_field=target_field,target_value=target_value,event_key_field=key_field,
        ttl_field=ttl_field,dedicated=dedicated,**notification)

def normalize_profile(value, existing, recipient_ids):
    ident = _identity(value,existing)
    value=migrate_profile(value)
    basic = normalize_section("basic",section_view("basic",value))
    result=dict(id=ident,name=_name(value),enabled=flag(value,"enabled"),
        recipient_ids=members(value,"recipient_ids",recipient_ids),
        valid_minutes=validity(value["valid_minutes"]),**basic,**normalize_content(value))
    result["recipient_overrides"]=normalize_overrides(value["recipient_overrides"],result)
    return result

def normalize_collection(kind, values, cfg, has_service):
    if not isinstance(values,list) or len(values)>100 or any(not isinstance(v,dict) for v in values):
        raise ValueError("配置列表无效")
    existing = {v["id"]:v for v in cfg[kind]}
    result = [normalize_recipient(v,existing,has_service) if kind=="recipients"
        else normalize_profile(v,existing,{r["id"] for r in cfg["recipients"]}) for v in values]
    if len({v["id"] for v in result})!=len(result):
        raise ValueError("配置标识重复")
    if len({v["name"].casefold() for v in result})!=len(result):
        raise ValueError("名称重复")
    if kind=="profiles":
        legacy_ids={r["id"] for r in cfg["recipients"] if r.get("legacy")}
        for profile in result:
            selected=set(profile["recipient_ids"])
            if selected & legacy_ids and selected - legacy_ids:
                raise ValueError("原群发目标与独立接收人不能同时加入同一方案")
    return result

def collection_changes(kind, result, cfg):
    changes={kind:result}
    if kind=="recipients":
        ids={r["id"] for r in result}
        changes["profiles"]=[dict(p,recipient_ids=[i for i in p["recipient_ids"] if i in ids],
            recipient_overrides={i:v for i,v in p.get("recipient_overrides",{}).items() if i in ids}) for p in cfg["profiles"]]
        for key in KINDS:
            changes[key]=[dict(r,**normalize_audience(dict(r,recipient_ids=[i for i in r.get("recipient_ids",[]) if i in ids]),ids)) for r in cfg[key]]
    else:
        ids={p["id"] for p in result}
        changes["default_profile_id"]=cfg["default_profile_id"] if cfg["default_profile_id"] in ids else (result[0]["id"] if result else "")
    return changes
