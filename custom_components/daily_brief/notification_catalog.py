"""Conservative notification discovery: a notify domain alone is not a capability."""
import re

MESSAGE_PLATFORMS = frozenset({
    "mobile_app", "telegram_bot", "telegram", "smtp", "html5", "webpush",
    "ntfy", "gotify", "pushover", "pushbullet", "discord", "slack",
    "signal_messenger", "matrix", "rest", "sns", "twilio", "xmpp",
    "persistent_notification", "notify", "cn_im_hub",
})
# The generic notify platform may represent a group; do not advertise it
# as an independent recipient unless the integration is explicitly known.
DISCOVERABLE_PLATFORMS = MESSAGE_PLATFORMS - {"notify", "rest", "persistent_notification", "cn_im_hub"}
GENERIC_ACTIONS = frozenset({"notify.notify", "notify.send_message"})
CONTROL_SERVICES = frozenset({"turn_on","turn_off","toggle","reload"})
DEVICE_PATTERN = re.compile(r"(^|[._])(?:xiaomi|miot|yunmai|linp|linptech|ftd|isa|loock|yeelink)(?:[._]|$)",re.I)
INTERNAL_PATTERN = re.compile(r"(?:内部|internal|(?:^|_)send_one(?:_|\s|$))",re.I)

def device_route(entity_id, platform=""):
    return bool(DEVICE_PATTERN.search(entity_id) or re.search(r"xiaomi|miot|yunmai",platform,re.I))

def discoverable_entity(entity_id, platform):
    return entity_id.startswith("notify.") and platform in DISCOVERABLE_PLATFORMS and not device_route(entity_id,platform)

def internal_script(action, name=""):
    return action.startswith("script.") and bool(INTERNAL_PATTERN.search(action+" "+name))

def blocked_action(action):
    domain,_,service=action.partition(".")
    return action in GENERIC_ACTIONS or service in CONTROL_SERVICES or domain=="notify" and device_route(action)

def check_route(value, previous, registry, has_service):
    """Reject newly selected unsafe routes, including crafted websocket requests."""
    channel=value.get("channel")
    if channel=="none":
        return
    if channel=="entity":
        entities=value.get("notify_entities",[])
        old=previous.get("notify_entities",[]) if previous.get("channel")=="entity" else []
        for entity_id in entities:
            entry=registry.async_get(entity_id)
            platform=entry.platform if entry else ""
            if device_route(entity_id,platform):
                raise ValueError("设备控制实体不能用作通知接收人")
            if entity_id not in old and not discoverable_entity(entity_id,platform):
                raise ValueError("无法确认该实体具备消息通知能力，请使用专属通知脚本")
        return
    action=value.get("notification_action","")
    domain,_,service=action.partition(".")
    unchanged=previous.get("channel")==channel and previous.get("notification_action")==action
    if blocked_action(action) and not (unchanged and previous.get("legacy") and action in GENERIC_ACTIONS):
        raise ValueError("请选择专属通知动作，不能使用设备控制或通用群发动作")
    if domain not in ("script","notify") or not has_service(domain,service):
        raise ValueError("请选择有效通知动作")
    entry=registry.async_get(action)
    if entry and device_route(action,entry.platform) and domain=="notify":
        raise ValueError("设备控制动作不能用作通知接收人")
