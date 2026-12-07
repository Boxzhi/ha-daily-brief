"""UI setup and options; every personal value is entered locally."""
from datetime import time
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
from .const import DOMAIN, MODULES, WEATHER_FIELDS, settings
from .record_config import (RecordValidationError, module_selection, normalize_modules,
                            normalize_records, record_view)

MODULE_LABELS=dict(zip(MODULES,["日期及星期","天气信息","天气异常提醒","生活建议","纪念日","生日提醒","成长记录"]))
FIELD_LABELS=dict(zip(WEATHER_FIELDS,["当前天气","今日预报","体感温度","湿度","风向风力","降雨提醒","降温提醒","PM2.5异常","紫外线异常","能见度异常","日出日落"]))
WEEK_LABELS={str(i):f"星期{'一二三四五六日'[i]}" for i in range(7)}

def choices(values,multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=[{"value":k,"label":v} for k,v in values.items()],multiple=multiple,
        mode=selector.SelectSelectorMode.DROPDOWN))

def optional(key, values, default=vol.UNDEFINED):
    value=values.get(key,default)
    return vol.Optional(key) if value is vol.UNDEFINED or value is None else vol.Optional(key,default=value)

def form(schema):
    return vol.Schema(schema)

def object_field(field_selector, label, *, required=True, default=vol.UNDEFINED):
    field = {"selector": field_selector, "label": label, "required": required}
    if default is not vol.UNDEFINED:
        field["default"] = default
    return field

def record_selector(kind):
    """HA 2026.12 native structured list; multiple items are draggable."""
    text = selector.TextSelector
    boolean = selector.BooleanSelector
    fields = {
        "name": object_field(text(), "名称或昵称（可包含 Emoji）"),
        "enabled": object_field(boolean(), "启用", default=True),
    }
    if kind != "growth":
        fields["calendar"] = object_field(choices({"solar":"公历","lunar":"农历"}), "日期类型", default="solar")
    fields["date"] = object_field(text(), "日期（YYYY-MM-DD 或 YYYY/M/D）")
    if kind == "growth":
        fields.update({
            "age": object_field(boolean(), "实际年龄", default=True),
            "days": object_field(boolean(), "出生累计天数", default=False),
            "weeks": object_field(boolean(), "出生累计周数", default=False),
        })
    else:
        fields["leap"] = object_field(boolean(), "农历闰月（仅农历有效）", default=False)
        fields["remind_days"] = object_field(
            selector.NumberSelector(selector.NumberSelectorConfig(min=0,max=365,step=1,mode=selector.NumberSelectorMode.BOX)),
            "提前提醒天数", default=30 if kind=="birthdays" else 365)
        if kind == "birthdays":
            fields["show_age"] = object_field(boolean(), "生日当天显示年龄", default=False)
        else:
            fields["mode"] = object_field(choices({"elapsed":"累计天数","countdown":"倒计时","both":"累计与倒计时","anniversary":"仅当天提醒"}), "展示方式", default="elapsed")
    # No 'reorder' flag is needed or accepted by this Core version.
    return selector.ObjectSelector({"fields":fields,"multiple":True,"label_field":"name","description_field":"date"})

def module_selector():
    return selector.ObjectSelector({
        "multiple":True,"label_field":"module",
        "fields":{"module":object_field(choices(MODULE_LABELS),"消息模块")}
    })

class DailyBriefConfigFlow(config_entries.ConfigFlow,domain=DOMAIN):
    VERSION=1
    async def async_step_user(self,user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="Daily Brief",data={})
        return self.async_show_form(step_id="user",data_schema=form({}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return DailyBriefOptionsFlow()

class DailyBriefOptionsFlow(config_entries.OptionsFlow):
    def __init__(self):
        self.channel=None

    @property
    def cfg(self): return settings(self.config_entry)

    def save(self,values):
        return self.async_create_entry(title="",data={**self.config_entry.options,**values})

    async def async_step_init(self,user_input=None):
        return self.async_show_menu(step_id="init",menu_options=[
            "basic","weather","anniversaries","birthdays","growth","modules","notification","preview"])

    async def async_step_basic(self,user_input=None):
        cfg=self.cfg
        errors={}
        if user_input is not None:
            if not user_input["weekdays"] or not user_input["title"].strip():
                errors["base"]="invalid_settings"
            elif user_input["catchup"] and time.fromisoformat(user_input["catchup_until"]) < time.fromisoformat(user_input["send_time"]):
                errors["catchup_until"]="invalid_time"
            else: return self.save(user_input)
            cfg={**cfg,**user_input}
        return self.async_show_form(step_id="basic",errors=errors,data_schema=form({
            vol.Required("auto",default=cfg["auto"]):bool,
            vol.Required("send_time",default=cfg["send_time"]):selector.TimeSelector(),
            vol.Required("weekdays",default=cfg["weekdays"]):choices(WEEK_LABELS,True),
            vol.Required("title",default=cfg["title"]):str,
            vol.Required("catchup",default=cfg["catchup"]):bool,
            vol.Required("catchup_until",default=cfg["catchup_until"]):selector.TimeSelector(),
        }))

    async def async_step_weather(self,user_input=None):
        cfg=self.cfg
        errors={}
        if user_input is not None:
            if not user_input["use_home"] and ("latitude" not in user_input or "longitude" not in user_input):
                errors["base"]="coordinates_required"
            else: return self.save(user_input)
            cfg={**cfg,**user_input}
        return self.async_show_form(step_id="weather",errors=errors,data_schema=form({
            vol.Required("use_home",default=cfg["use_home"]):bool,
            optional("latitude",cfg):vol.All(vol.Coerce(float),vol.Range(min=-90,max=90)),
            optional("longitude",cfg):vol.All(vol.Coerce(float),vol.Range(min=-180,max=180)),
            optional("place",cfg,""):str,
            vol.Required("weather_fields",default=cfg["weather_fields"]):choices(FIELD_LABELS,True),
        }))

    async def async_step_modules(self,user_input=None):
        cfg=self.cfg
        values=module_selection(cfg)
        errors={}
        if user_input is not None:
            values=user_input.get("modules", [])
            try:
                result=normalize_modules(values,cfg.get("module_order",MODULES))
            except ValueError:
                errors["modules"]="invalid_order"
            else:
                return self.save(result)
        return self.async_show_form(step_id="modules",errors=errors,data_schema=form({
            vol.Optional("modules",default=values):module_selector(),
        }))

    async def async_step_anniversaries(self,user_input=None):
        return await self._records("anniversaries",user_input)

    async def async_step_birthdays(self,user_input=None):
        return await self._records("birthdays",user_input)

    async def async_step_growth(self,user_input=None):
        return await self._records("growth",user_input)

    async def _records(self,kind,user_input):
        previous=self.cfg[kind]
        values=[record_view(kind,record) for record in previous]
        errors={}
        row=""
        if user_input is not None:
            values=user_input.get("records", [])
            try:
                records=normalize_records(kind,values,previous,dt_util.now().date())
            except RecordValidationError as exc:
                errors["records"]="invalid_records"
                row=f"第 {exc.index} 条记录：请检查名称、日期及提醒设置。"
            else:
                return self.save({kind:records})
        return self.async_show_form(step_id=kind,errors=errors,
            data_schema=form({vol.Optional("records",default=values):record_selector(kind)}),
            description_placeholders={"validation":row})

    async def async_step_notification(self,user_input=None):
        if user_input is not None:
            self.channel=user_input["channel"]
            if self.channel=="none": return self.save({"channel":"none"})
            return await self.async_step_channel()
        return self.async_show_form(step_id="notification",data_schema=form({
            vol.Required("channel",default=self.cfg["channel"]):choices({"none":"未配置 / 禁用","entity":"通知实体","action":"通知动作","script":"自定义脚本"})}))

    async def async_step_channel(self,user_input=None):
        cfg=self.cfg
        errors={}
        if user_input is not None:
            extra=user_input.get("notification_data",{})
            if not isinstance(extra,dict):
                errors["notification_data"]="invalid_data"
            elif self.channel=="entity":
                if not user_input["notify_entities"]: errors["base"]="invalid_channel"
            else:
                action=user_input["notification_action"]
                domain,_,service=action.partition(".")
                msg=user_input["message_field"].strip()
                title=user_input.get("title_field","").strip()
                if not msg or msg==title or domain not in ("notify","script") or not self.hass.services.has_service(domain,service):
                    errors["base"]="invalid_channel"
                elif self.channel=="script" and domain!="script":
                    errors["base"]="invalid_channel"
            if not errors: return self.save({"channel":self.channel,**user_input})
            cfg={**cfg,**user_input}
        schema={}
        if self.channel=="entity":
            schema[vol.Required("notify_entities",default=cfg.get("notify_entities",[]))]=selector.EntitySelector(
                selector.EntitySelectorConfig(domain="notify",multiple=True))
            schema[vol.Required("include_title",default=cfg.get("include_title",True))]=bool
        else:
            services=self.hass.services.async_services()
            domain="script" if self.channel=="script" else "notify"
            options={f"{domain}.{s}":f"{domain}.{s}" for s in services.get(domain,{}) if s not in {"turn_on","turn_off","toggle","reload"}}
            current=cfg.get("notification_action")
            if self.channel=="script":
                if not options: return self.async_abort(reason="no_actions")
                schema[vol.Required("notification_action",default=current if current in options else next(iter(options)))]=choices(options)
            else:
                schema[vol.Required("notification_action",default=current if current and current.startswith("notify.") else "")]=str
            schema[vol.Required("message_field",default=cfg.get("message_field","message"))]=str
            schema[optional("title_field",cfg,"title")]=str
        schema[optional("notification_data",cfg,{})]=selector.ObjectSelector()
        return self.async_show_form(step_id="channel",errors=errors,data_schema=form(schema))

    async def async_step_preview(self,user_input=None):
        if user_input is not None:
            return self.async_abort(reason="preview_closed")
        runtime=self.hass.data.get(DOMAIN,{}).get(self.config_entry.entry_id)
        if runtime is None: return self.async_abort(reason="not_loaded")
        try:
            brief=await runtime.preview()
        except Exception:
            return self.async_abort(reason="preview_failed")
        return self.async_show_form(step_id="preview",data_schema=form({}),
            description_placeholders={"message":brief["title"]+"\n\n"+brief["message"]})
