"""UI setup and options; every personal value is entered locally."""
from datetime import date, time
import uuid
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
from .const import DOMAIN, MODULES, WEATHER_FIELDS, settings
from .dates import ICON_CHOICES, ICON_DEFAULTS, normalize_date, normalize_icon, origin

MODULE_LABELS=dict(zip(MODULES,["日期及星期","天气信息","天气异常提醒","生活建议","纪念日","生日提醒","成长记录"]))
FIELD_LABELS=dict(zip(WEATHER_FIELDS,["当前天气","今日预报","体感温度","湿度","风向风力","降雨提醒","降温提醒","PM2.5异常","紫外线异常","能见度异常","日出日落"]))
WEEK_LABELS={str(i):f"星期{'一二三四五六日'[i]}" for i in range(7)}

def choices(values,multiple=False,custom=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=[{"value":k,"label":v} for k,v in values.items()],multiple=multiple,
        mode=selector.SelectSelectorMode.DROPDOWN,custom_value=custom))

def optional(key, values, default=vol.UNDEFINED):
    value=values.get(key,default)
    return vol.Optional(key) if value is vol.UNDEFINED or value is None else vol.Optional(key,default=value)

def form(schema):
    return vol.Schema(schema)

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
        self.kind=None
        self.record=None
        self.index=None
        self.operation=None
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
        if user_input is not None:
            enabled=user_input["enabled"]
            ordered=user_input["order"].replace("，",",").replace(" ","").split(",")
            if len(ordered)==len(MODULES) and set(ordered)==set(MODULES):
                return self.save({"modules":[k for k in ordered if k in enabled],"module_order":ordered})
            cfg={**cfg,"modules":enabled}
            errors={"order":"invalid_order"}
        else: errors={}
        order=cfg.get("module_order",MODULES)
        return self.async_show_form(step_id="modules",errors=errors,data_schema=form({
            vol.Required("enabled",default=cfg["modules"]):choices(MODULE_LABELS,True),
            vol.Required("order",default=",".join(order)):str,
        }))

    async def async_step_anniversaries(self,user_input=None):
        self.kind="anniversaries"
        return await self.async_step_records()
    async def async_step_birthdays(self,user_input=None):
        self.kind="birthdays"
        return await self.async_step_records()
    async def async_step_growth(self,user_input=None):
        self.kind="growth"
        return await self.async_step_records()

    async def async_step_records(self,user_input=None):
        records=self.cfg[self.kind]
        if user_input is not None:
            self.operation=user_input["operation"]
            if self.operation=="add":
                self.index=None
                self.record={}
                return await self.async_step_record()
            self.index=int(user_input["record"])
            if not 0<=self.index<len(records): return self.async_abort(reason="invalid_record")
            self.record=dict(records[self.index])
            if self.operation=="edit": return await self.async_step_record()
            if self.operation=="delete": return await self.async_step_delete()
            target=self.index+(-1 if self.operation=="up" else 1)
            if 0<=target<len(records):
                records=list(records)
                records[self.index],records[target]=records[target],records[self.index]
            return self.save({self.kind:records})
        actions={"add":"添加"}
        if records: actions.update(edit="编辑",delete="删除",up="上移",down="下移")
        schema={vol.Required("operation",default="add"):choices(actions)}
        if records:
            schema[vol.Required("record",default="0")]=choices({str(i):r["name"] for i,r in enumerate(records)})
        return self.async_show_form(step_id="records",data_schema=form(schema),
            description_placeholders={"category":{"anniversaries":"纪念日","birthdays":"生日","growth":"成长记录"}[self.kind],"count":str(len(records))})

    async def async_step_delete(self,user_input=None):
        if user_input is not None:
            records=list(self.cfg[self.kind])
            del records[self.index]
            return self.save({self.kind:records})
        return self.async_show_form(step_id="delete",data_schema=form({}),
            description_placeholders={"name":self.record["name"]})

    async def async_step_record(self,user_input=None):
        r=self.record
        errors={}
        if user_input is not None:
            r={**r,**user_input}
            try:
                if not r["name"].strip() or len(r["name"])>80: raise ValueError()
                if r.get("calendar") != "lunar":
                    r["date"]=normalize_date(r["date"])
                start=origin(r)
                if self.kind in ("growth","birthdays") and start>dt_util.now().date(): raise ValueError()
            except (KeyError,ValueError,TypeError):
                errors["base"]="invalid_date"
            else:
                try:
                    r["icon"]=normalize_icon(r.get("icon",ICON_DEFAULTS[self.kind]))
                except (ValueError,TypeError,AttributeError):
                    errors["icon"]="invalid_icon"
            if not errors:
                r["name"]=r["name"].strip()
                r.setdefault("id",uuid.uuid4().hex)
                if r.get("calendar")!="lunar":
                    for key in ("year","month","day","leap"): r.pop(key,None)
                else: r.pop("date",None)
                records=list(self.cfg[self.kind])
                if self.index is None: records.append(r)
                else: records[self.index]=r
                return self.save({self.kind:records})
        schema={
            vol.Required("name",default=r.get("name","")):str,
            vol.Required("enabled",default=r.get("enabled",True)):bool,
            vol.Required("icon",default=r.get("icon",ICON_DEFAULTS[self.kind])):choices(ICON_CHOICES,custom=True),
        }
        if self.kind=="growth":
            schema.update({vol.Required("date",default=r.get("date","")):str,
                vol.Required("age",default=r.get("age",True)):bool,
                vol.Required("days",default=r.get("days",False)):bool,
                vol.Required("weeks",default=r.get("weeks",False)):bool})
        else:
            schema.update({
                vol.Required("calendar",default=r.get("calendar","solar")):choices({"solar":"公历","lunar":"农历"}),
                optional("date",r):str,
                optional("year",r):vol.All(vol.Coerce(int),vol.Range(min=1900,max=2099)),
                optional("month",r):vol.All(vol.Coerce(int),vol.Range(min=1,max=12)),
                optional("day",r):vol.All(vol.Coerce(int),vol.Range(min=1,max=30)),
                vol.Required("leap",default=r.get("leap",False)):bool,
                vol.Required("remind_days",default=r.get("remind_days",30 if self.kind=="birthdays" else 365)):vol.All(vol.Coerce(int),vol.Range(min=0,max=365)),
            })
            if self.kind=="birthdays":
                schema[vol.Required("show_age",default=r.get("show_age",False))]=bool
            else:
                schema[vol.Required("mode",default=r.get("mode","elapsed"))]=choices({"elapsed":"累计天数","countdown":"倒计时","both":"累计与倒计时","anniversary":"仅当天提醒"})
        return self.async_show_form(step_id="record",errors=errors,data_schema=form(schema))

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
