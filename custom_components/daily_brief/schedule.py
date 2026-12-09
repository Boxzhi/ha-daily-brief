"""Effective configuration and pure per-recipient scheduling rules."""
from datetime import datetime, time, timedelta, timezone
from .const import MODULES, WEATHER_FIELDS
from .settings_config import normalize_section, section_view, members

SCHEDULE_FIELDS = ("auto", "send_time", "weekdays", "catchup", "catchup_until", "valid_minutes")
CONTENT_FIELDS = ("title", "modules", "module_order", "weather_fields", "custom_text")
OVERRIDE_FIELDS = frozenset(SCHEDULE_FIELDS + CONTENT_FIELDS)
NEW_WEATHER = {"remaining","tomorrow","next24","air_quality","official_alerts","minutely","tomorrow_cooling","tomorrow_rain"}


def custom_text(value):
    if not isinstance(value,str) or len(value)>2000 or "\x00" in value:
        raise ValueError("自定义内容最多2000字符")
    return value.replace("\r\n","\n").replace("\r","\n").strip()


def validity(value):
    if value is None: return None
    if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=1440:
        raise ValueError("通知有效期须为1至1440分钟")
    return value


def migrate_profile(profile):
    result=dict(profile)
    result["module_order"]=list(dict.fromkeys([*profile.get("module_order",profile.get("modules",[])),*MODULES]))
    # Existing alerts module always displayed official warnings.
    if "recipient_overrides" not in profile:
        result["weather_fields"]=list(dict.fromkeys([*profile.get("weather_fields",[]),"official_alerts"]))
    result.setdefault("recipient_overrides",{})
    result.setdefault("valid_minutes",None)
    result.setdefault("custom_text","")
    return result


def effective_profile(profile,recipient_id):
    result={**profile,**profile.get("recipient_overrides",{}).get(recipient_id,{})}
    result["auto"]=bool(profile["auto"] and result["auto"])
    return result


def normalize_content(value):
    order=members(value,"module_order",MODULES)
    modules=members(value,"modules",MODULES)
    if set(order)!=set(MODULES):
        raise ValueError("消息模块顺序不完整")
    return {"module_order":order,"modules":[k for k in order if k in modules],
            "weather_fields":members(value,"weather_fields",WEATHER_FIELDS),
            "custom_text":custom_text(value.get("custom_text",""))}


def normalize_overrides(value,profile):
    if not isinstance(value,dict) or set(value)-set(profile["recipient_ids"]):
        raise ValueError("独立配置接收人无效")
    result={}
    for ident,override in value.items():
        if not isinstance(override,dict) or set(override)-OVERRIDE_FIELDS:
            raise ValueError("独立配置字段无效")
        merged={**profile,**override}
        basic=normalize_section("basic",section_view("basic",merged))
        normalized={**basic,**normalize_content(merged),"valid_minutes":validity(merged["valid_minutes"])}
        # Order and enabled modules must be saved together to avoid inherited order mismatch.
        if ("modules" in override)!=("module_order" in override):
            raise ValueError("独立消息模块及顺序必须同时设置")
        result[ident]={k:normalized[k] for k in override}
    return {k:v for k,v in result.items() if v}


def schedule_signature(cfg,profile,recipient):
    p=effective_profile(profile,recipient["id"])
    return [bool(cfg["global_auto"]),bool(profile["enabled"]),bool(profile["auto"]),
            bool(recipient["enabled"]),recipient["id"] in profile["recipient_ids"],
            *[p[k] for k in SCHEDULE_FIELDS]]


def schedule_window(profile, now):
    """Start minute allowed; catchup deadline is exclusive, never across midnight."""
    day=now.date()
    start=datetime.combine(day,time.fromisoformat(profile["send_time"]),now.tzinfo)
    minute_end=start+timedelta(minutes=1)
    end=(max(minute_end,datetime.combine(day,time.fromisoformat(profile["catchup_until"]),now.tzinfo))
         if profile["catchup"] else minute_end)
    end=min(end,datetime.combine(day+timedelta(days=1),time.min,now.tzinfo))
    # datetime comparisons use UTC for DST fold safety.
    return start,end


def due(profile,now,active_since):
    if not profile["auto"] or str(now.weekday()) not in profile["weekdays"]:
        return False
    start,end=schedule_window(profile,now)
    utc=lambda x:x.astimezone(timezone.utc)
    # Skip nonexistent wall-clock times, rather than silently shifting the notification.
    if utc(start).astimezone(now.tzinfo).replace(tzinfo=None)!=start.replace(tzinfo=None):
        return False
    return utc(active_since)<=utc(start) and utc(start)<=utc(now)<utc(end)


def terminal_attempt(value):
    """Cancelled/expired-before-call are known not to have been dispatched."""
    return value is not None and value not in ("cancelled","expired_before_dispatch")


def delivery_deadline(profile,now):
    start,end=schedule_window(profile,now)
    midnight=datetime.combine(now.date()+timedelta(days=1),time.min,now.tzinfo)
    duration=profile.get("valid_minutes")
    if profile["catchup"]:
        return min(end,now+timedelta(minutes=duration),midnight) if duration is not None else min(end,midnight)
    return min(start+timedelta(minutes=duration or 180),midnight)
