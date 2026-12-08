"""Validation and projection for the unified admin configuration panel."""
from datetime import time
import math
import re
from .const import MODULES, WEATHER_FIELDS

SECTIONS = {
    "basic": ("auto", "send_time", "weekdays", "title", "catchup", "catchup_until"),
    "weather": ("use_home", "latitude", "longitude", "place", "weather_fields"),
    "modules": ("modules", "module_order"),
    "notification": ("channel", "notification_action", "notify_entities", "include_title",
                     "message_field", "title_field", "notification_data"),
}

def section_view(section, cfg):
    defaults = {"latitude": None, "longitude": None, "module_order": MODULES,
                "notification_action": "", "notify_entities": [], "include_title": True,
                "message_field": "message", "title_field": "title", "notification_data": {}}
    view = {k: cfg.get(k, defaults.get(k)) for k in SECTIONS[section]}
    if section == "modules":
        enabled = [k for k in cfg["modules"] if k in MODULES]
        order = list(dict.fromkeys(k for k in [*view["module_order"], *MODULES] if k in MODULES))
        # Runtime historically used modules, not module_order, for enabled order.
        if [k for k in order if k in enabled] != enabled:
            order = enabled + [k for k in order if k not in enabled]
        view.update(modules=enabled, module_order=order)
    return view

def flag(data, key):
    value = data.get(key)
    if not isinstance(value, bool):
        raise ValueError("开关值无效")
    return value

def text(data, key, max_length=256):
    value = data.get(key)
    if not isinstance(value, str) or len(value) > max_length or "\n" in value or "\r" in value:
        raise ValueError("文本字段无效")
    return value.strip()

def members(data, key, allowed):
    value = data.get(key)
    if not isinstance(value, list) or any(not isinstance(x, str) or x not in allowed for x in value) or len(value) != len(set(value)):
        raise ValueError("选项无效或重复")
    return value

def clock(data, key):
    value = text(data, key, 8)
    if not re.fullmatch(r"\d{2}:\d{2}(?::\d{2})?", value):
        raise ValueError("时间格式无效")
    try:
        parsed = time.fromisoformat(value)
    except ValueError:
        raise ValueError("时间格式无效") from None
    return parsed.replace(second=0).isoformat()

def coordinate(data, key, limit):
    value = data.get(key)
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not -limit <= value <= limit:
        raise ValueError("经纬度无效")
    return float(value)

def normalize_section(section, data, has_service=None):
    if not isinstance(data, dict) or set(data) - set(SECTIONS[section]):
        raise ValueError("配置字段无效")
    if section == "basic":
        title = text(data, "title")
        weekdays = members(data, "weekdays", {str(i) for i in range(7)})
        if not title or not weekdays:
            raise ValueError("请输入标题并至少选择一天")
        send, until = clock(data, "send_time"), clock(data, "catchup_until")
        catchup = flag(data, "catchup")
        if catchup and until < send:
            raise ValueError("补发截止时间不能早于推送时间")
        return dict(auto=flag(data,"auto"), title=title, weekdays=weekdays, send_time=send, catchup=catchup, catchup_until=until)
    if section == "weather":
        home = flag(data, "use_home")
        latitude, longitude = coordinate(data, "latitude", 90), coordinate(data, "longitude", 180)
        if not home and (latitude is None or longitude is None):
            raise ValueError("请填写有效经纬度")
        return dict(use_home=home, latitude=latitude, longitude=longitude, place=text(data,"place"), weather_fields=members(data,"weather_fields",WEATHER_FIELDS))
    if section == "modules":
        order = members(data,"module_order",MODULES)
        enabled = members(data,"modules",MODULES)
        if set(order) != set(MODULES):
            raise ValueError("必须保留全部七个模块")
        return dict(module_order=order, modules=[k for k in order if k in enabled])
    channel = data.get("channel")
    if channel not in ("none","entity","action","script"):
        raise ValueError("通知方式无效")
    if channel == "none":
        return {"channel":"none"}
    extra = data.get("notification_data", {})
    if not isinstance(extra, dict) or any(not isinstance(k,str) for k in extra):
        raise ValueError("附加参数必须是 JSON 对象")
    if channel == "entity":
        entities = data.get("notify_entities")
        if not isinstance(entities,list) or not entities or any(not isinstance(x,str) or not re.fullmatch(r"notify\.[a-z0-9_]+",x) for x in entities) or len(set(entities))!=len(entities):
            raise ValueError("请选择通知实体")
        return dict(channel=channel,notify_entities=entities,include_title=flag(data,"include_title"),notification_data=extra)
    action = text(data,"notification_action")
    domain,sep,service = action.partition(".")
    message,title = text(data,"message_field"),text(data,"title_field")
    expected = "script" if channel=="script" else "notify"
    if domain!=expected or not sep or not service or service in ("turn_on","turn_off","toggle","reload") or not has_service or not has_service(domain,service):
        raise ValueError("请选择有效的通知动作")
    if not message or message==title:
        raise ValueError("标题与消息参数不能重复，消息参数不能为空")
    return dict(channel=channel,notification_action=action,message_field=message,title_field=title,notification_data=extra)
