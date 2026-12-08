import sys
import types
from pathlib import Path
package=types.ModuleType("daily_brief")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from types import SimpleNamespace
import pytest
from daily_brief.notification_catalog import discoverable_entity, device_route, internal_script, blocked_action, check_route

class Registry:
    def async_get(self,id):
        return SimpleNamespace(platform={"notify.phone":"mobile_app","notify.reset":"xiaomi_miot","notify.unknown":"custom_provider"}.get(id,""))

def test_catalog_only_discoverable_message_entities():
    assert discoverable_entity("notify.phone","mobile_app")
    assert not discoverable_entity("notify.xiaomi_cn_reset","mobile_app")
    assert not discoverable_entity("notify.reset","xiaomi_miot")
    assert not discoverable_entity("notify.unknown","custom_provider")
    assert internal_script("script.wechat_send_one","")
    assert internal_script("script.helper","微信发送（内部）")
    assert not internal_script("script.wechat_notify","微信统一通知")
    assert blocked_action("notify.notify") and blocked_action("notify.send_message")
    assert blocked_action("notify.yunmai_cn_delete")
    assert not blocked_action("notify.mobile_app_phone")

def test_new_unsafe_routes_rejected_but_existing_verified_route_preserved():
    registry=Registry()
    has=lambda *args:True
    check_route({"channel":"entity","notify_entities":["notify.phone"]},{},registry,has)
    for id in ["notify.reset","notify.unknown","notify.xiaomi_cn_reset"]:
        with pytest.raises(ValueError):
            check_route({"channel":"entity","notify_entities":[id]},{},registry,has)
    for id in ["notify.notify","notify.send_message","notify.xiaomi_cn_reset"]:
        with pytest.raises(ValueError):
            check_route({"channel":"action","notification_action":id},{},registry,has)
    old={"channel":"action","notification_action":"notify.notify","legacy":True}
    check_route(old,old,registry,has)
    check_route({"channel":"script","notification_action":"script.custom"},{},registry,has)
