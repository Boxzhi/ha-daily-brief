import sys
import types
from pathlib import Path
package=types.ModuleType("daily_brief")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from daily_brief.notification_format import preview_text

ROUTE={"channel":"script","notification_action":"script.wechat_notify","message_field":"message","title_field":"title"}
BODY="12月9日 · 星期三\n\n🌫️ 浦口"

def test_wechat_title_and_blank():
    assert preview_text({"title":"每日早报","message":BODY},ROUTE)=="【每日早报】\n\n"+BODY
    for title in ("","  ",None):
        assert preview_text({"title":title,"message":BODY},ROUTE)==BODY

def test_wechat_level_and_advice():
    route={**ROUTE,"notification_data":{"level":"warning","advice":"注意<br>安全"}}
    assert preview_text({"title":"天气","message":BODY},route)=="⚠️【天气】\n\n"+BODY+"\n\n注意\n安全"
    assert preview_text({"title":"","message":BODY},route)=="⚠️\n\n"+BODY+"\n\n注意\n安全"

def test_other_routes_do_not_assume_wechat_format():
    brief={"title":"每日早报","message":BODY}
    assert preview_text(brief,{"channel":"entity","include_title":False})==BODY
    assert preview_text(brief,{"channel":"entity","include_title":True})=="每日早报\n\n"+BODY
    assert preview_text(brief,{**ROUTE,"notification_action":"script.example"})=="每日早报\n\n"+BODY
    assert preview_text(brief,{**ROUTE,"title_field":""})==BODY
