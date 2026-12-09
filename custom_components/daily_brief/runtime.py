"""Independent dispatch, shared location weather, persistent attempt ledger."""
import asyncio
from datetime import time, datetime, timedelta
import logging
from copy import deepcopy
from time import monotonic
from uuid import uuid4
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from .notification_catalog import device_route, blocked_action, GENERIC_ACTIONS
from .const import DOMAIN, settings
from .formatter import render
from .notification_format import preview_text
from .schedule import effective_profile, schedule_signature, due, schedule_window, delivery_deadline, terminal_attempt
from .weather import fetch_weather, requested_parts
from .profiles import migrate, profile_for, targets_for, recipient_config, LEGACY, DEFAULT_PROFILE, LOCATION_MAX_MINUTES

_LOGGER = logging.getLogger(__name__)

class BriefRuntime:
    def __init__(self,hass,entry):
        self.hass,self.entry=hass,entry
        self.store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}")
        self.meta={}
        self.lock=asyncio.Lock()
        self.status="idle"
        self._previews={}
        self.closing=False
        self._active=set()
        self._inflight=set()
        self._save_lock=asyncio.Lock()
        self._slots=asyncio.Semaphore(8)

    @property
    def cfg(self): return migrate(settings(self.entry))

    @property
    def signal(self): return f"{DOMAIN}_{self.entry.entry_id}"

    async def load(self):
        self.meta=await self.store.async_load() or {}
        self.status=self.meta.get("status","idle")
        ledger=self.meta.setdefault("attempts",{})
        self.meta.setdefault("history",[])
        if self.meta.get("attempt_day") and not self.meta.get("migrated_attempt"):
            day=self.meta["attempt_day"]
            ledger[self.key(DEFAULT_PROFILE,LEGACY,day)]=self.meta.get("status","delivery_unknown")
            self.meta["migrated_attempt"]=True
        for record in self.meta["history"]:
            if record["status"]=="sending": record["status"]="delivery_unknown"
        for key,value in list(ledger.items()):
            if value=="sending": ledger[key]="delivery_unknown"
        if self.status=="sending": self.status="delivery_unknown"
        self.meta["status"]=self.status
        self.prune()
        self.sync_schedules(self.cfg,dt_util.now())
        await self.save_meta()

    async def save_meta(self):
        async with self._save_lock:
            await self.store.async_save(deepcopy(self.meta))

    async def drain(self):
        tasks=[t for t in self._active if t is not asyncio.current_task()]
        if tasks: await asyncio.gather(*tasks,return_exceptions=True)

    @staticmethod
    def key(profile,recipient,day): return f"{profile}|{recipient}|{day}"

    def prune(self):
        now=dt_util.now()
        cutoff=(now.date()-timedelta(days=2)).isoformat()
        self.meta["attempts"]={k:v for k,v in self.meta["attempts"].items() if k.rsplit("|",1)[-1]>=cutoff}
        history_cutoff=(now-timedelta(days=self.cfg.get("history_days",30))).isoformat()
        self.meta["history"]=[r for r in self.meta["history"] if r["time"]>=history_cutoff][-2000:]

    def sync_schedules(self,cfg,now):
        old=self.meta.get("schedule_seen")
        initial=old is None
        old=old or {}
        seen={}
        for profile in cfg["profiles"]:
            for recipient in cfg["recipients"]:
                if recipient["id"] not in profile["recipient_ids"]:
                    continue
                key=self.key(profile["id"],recipient["id"],"schedule")
                signature=schedule_signature(cfg,profile,recipient)
                record=old.get(key,{})
                # On first migration, preserve the existing schedule but never retroactively
                # activate a newly customized or newly created task.
                since=record.get("since") if record.get("signature")==signature else None
                if not since:
                    since=now.replace(hour=0,minute=0,second=0,microsecond=0).isoformat() if initial and (self.meta.get("history") or self.meta.get("attempts")) else now.isoformat()
                seen[key]={"signature":signature,"since":since}
        self.meta["schedule_seen"]=seen
        cutoff=(now.date()-timedelta(days=2)).isoformat()
        self.meta["generation_failures"]={k:v for k,v in self.meta.get("generation_failures",{}).items() if k.rsplit("|",1)[-1]>=cutoff}

    def changed(self,status):
        self.status=status
        self.meta["status"]=status
        async_dispatcher_send(self.hass,self.signal)

    def location(self,cfg,recipient):
        mode=recipient.get("location_mode","home")
        def fixed(kind, fallback=False):
            place=recipient.get("fallback_place",recipient.get("place","")) if fallback else recipient.get("place","")
            if kind=="none": return None
            if kind=="home":
                return dict(use_home=True,place=place)
            if kind=="custom":
                return dict(use_home=False,latitude=recipient["latitude"],longitude=recipient["longitude"],place=place)
            return dict(use_home=True,place=place)
        if mode!="entity": return fixed(mode)
        state=self.hass.states.get(recipient.get("location_entity",""))
        if state and state.state not in ("unknown","unavailable"):
            lat,lon=state.attributes.get("latitude"),state.attributes.get("longitude")
            stamp=getattr(state,"last_reported",state.last_updated)
            if isinstance(lat,(int,float)) and isinstance(lon,(int,float)) and -90<=lat<=90 and -180<=lon<=180 and dt_util.now()-stamp<=timedelta(minutes=LOCATION_MAX_MINUTES):
                return dict(use_home=False,latitude=lat,longitude=lon,place=recipient.get("place") or state.attributes.get("friendly_name","当地"))
        return fixed(recipient.get("fallback_mode","home"),fallback=True)

    async def weather(self,cfg,profile,recipient,today,*,loc=None):
        if not set(profile["modules"]) & {"weather","alerts","advice"}: return None
        if loc is None: return None
        lat=self.hass.config.latitude if loc["use_home"] else loc["latitude"]
        lon=self.hass.config.longitude if loc["use_home"] else loc["longitude"]
        if lat is None or lon is None: return None
        return await fetch_weather(self.hass,{**cfg,**loc,"modules":profile["modules"],
                                               "weather_fields":profile["weather_fields"]},today,clock=dt_util.now)

    async def generate_one(self,cfg,profile,recipient):
        today=dt_util.now().date()
        merged=recipient_config(cfg,profile,recipient)
        effective=effective_profile(profile,recipient["id"])
        loc=self.location(cfg,recipient)
        needs_weather=bool(requested_parts(effective))
        weather=await self.weather(cfg,effective,recipient,today,loc=loc) if needs_weather else None
        if loc is None or not needs_weather:
            merged["modules"]=[k for k in merged["modules"] if k not in ("weather","alerts","advice")]
        message=render(today,weather,merged)
        self.meta["last_generated"]=dt_util.now().isoformat()
        await self.save_meta()
        async_dispatcher_send(self.hass,self.signal)
        brief=dict(title=effective["title"],message=message,recipient_id=recipient["id"],profile_id=profile["id"])
        brief["preview_text"]=preview_text(brief,recipient)
        brief["generated_date"]=today.isoformat()
        brief["weather_failed"]=weather is None and loc is not None and needs_weather
        return brief

    async def generate(self,profile_id=None,recipient_id=None):
        cfg=self.cfg
        profile=profile_for(cfg,profile_id)
        if not profile: raise HomeAssistantError("Notification profile not found")
        recipients=targets_for(cfg,profile,recipient_id)
        if not recipients:
            if recipient_id: raise HomeAssistantError("Recipient is not enabled in profile")
            # An unconfigured installation can preview date/weather only; never expose private records.
            if not cfg["recipients"]:
                return await self.generate_one(cfg,profile,dict(id="",location_mode="home",enabled=True))
            raise HomeAssistantError("No enabled recipients")
        messages=[await self.generate_one(cfg,profile,r) for r in recipients]
        return messages[0] if len(messages)==1 else {"messages":messages}

    async def preview(self,profile_id=None,recipient_id=None):
        task=asyncio.current_task()
        self._active.add(task)
        try:
            return await self._preview(profile_id,recipient_id)
        finally:
            self._active.discard(task)

    async def _preview(self,profile_id=None,recipient_id=None):
        async with self.lock:
            if self.closing: raise HomeAssistantError("集成正在重载")
            cfg=self.cfg
            day=dt_util.now().date()
            result=await self.generate(profile_id,recipient_id)
            if day!=dt_util.now().date(): raise HomeAssistantError("日期已变化，请重新生成")
            if self.closing or cfg!=self.cfg: raise HomeAssistantError("配置已变更，请重新生成")
            if "messages" not in result and result.get("recipient_id"):
                now=monotonic()
                self._previews={k:v for k,v in self._previews.items() if now-v[0]<600}
                while len(self._previews)>=32:
                    self._previews.pop(next(iter(self._previews)))
                token=uuid4().hex
                self._previews[token]=(now,deepcopy(cfg),day,deepcopy(result))
                result["preview_id"]=token
            return result

    def consume_preview(self,token,cfg,profile,recipients):
        record=self._previews.pop(token,None)
        if not record or len(recipients)!=1:
            raise HomeAssistantError("预览已失效，请重新生成")
        created,old_cfg,day,brief=record
        if (monotonic()-created>=600 or day!=dt_util.now().date() or old_cfg!=cfg
                or brief["profile_id"]!=profile["id"] or brief["recipient_id"]!=recipients[0]["id"]):
            raise HomeAssistantError("预览已失效，请重新生成")
        return brief

    async def deliver(self,brief,recipient,event_key,ttl):
        channel=recipient["channel"]
        if channel=="none": raise HomeAssistantError("Notification channel is not configured")
        data=dict(recipient.get("notification_data",{}))
        if channel=="entity":
            from homeassistant.helpers import entity_registry as er
            registry=er.async_get(self.hass)
            for entity_id in recipient["notify_entities"]:
                entry=registry.async_get(entity_id)
                if device_route(entity_id,entry.platform if entry else ""):
                    raise HomeAssistantError("Device control entity is not a notification recipient")
            domain,service="notify","send_message"
            data["message"]=brief["message"]
            if recipient.get("include_title",True) and brief["title"]: data["title"]=brief["title"]
            target={"entity_id":recipient["notify_entities"]}
        else:
            action=recipient["notification_action"]
            if blocked_action(action) and not (recipient.get("legacy") and action in GENERIC_ACTIONS):
                raise HomeAssistantError("Unsafe notification action")
            domain,service=action.split(".",1)
            data[recipient.get("message_field","message")]=brief["message"]
            if recipient.get("title_field","title"):
                data[recipient.get("title_field","title")]=brief["title"]
            target=None
            field=recipient.get("target_field")
            if field:
                value=recipient.get("target_value","").strip()
                if not value: raise HomeAssistantError("Empty notification target")
                data[field]=value
            elif not recipient.get("legacy") and not recipient.get("dedicated"):
                raise HomeAssistantError("Recipient routing is not configured")
            if recipient.get("event_key_field"): data[recipient["event_key_field"]]=event_key
            if recipient.get("ttl_field"): data[recipient["ttl_field"]]=ttl
        if not self.hass.services.has_service(domain,service):
            raise HomeAssistantError("Notification action is unavailable")
        await self.hass.services.async_call(domain,service,data,target=target,blocking=True)

    async def send(self,automatic=False,profile_id=None,recipient_id=None,preview_id=None,trigger_at=None):
        if self.closing:
            if automatic: return
            raise HomeAssistantError("集成正在重载")
        task=asyncio.current_task()
        self._active.add(task)
        try:
            cfg=self.cfg
            profile=profile_for(cfg,profile_id)
            if not profile or not profile["enabled"]:
                if automatic: return
                raise HomeAssistantError("Notification profile is disabled or missing")
            recipients=targets_for(cfg,profile,recipient_id)
            if not recipients:
                if automatic: return
                raise HomeAssistantError("Configure an enabled recipient first")
            if any(r.get("legacy") for r in recipients) and len(recipients)>1:
                raise HomeAssistantError("Legacy broadcast target cannot be combined with personal recipients")
            prepared=self.consume_preview(preview_id,cfg,profile,recipients) if preview_id and not automatic else None
            now=dt_util.now()
            if automatic and trigger_at and trigger_at.date()!=now.date(): return
            self.sync_schedules(cfg,now)
            self.prune()
            # Preserve explicit order of results without serializing network calls.
            rows=await asyncio.gather(*(self.dispatch_one(cfg,profile,r,automatic,prepared,now.date()) for r in recipients),return_exceptions=True)
            results=[]
            for row in rows:
                if isinstance(row,asyncio.CancelledError):
                    if not automatic: raise row
                elif isinstance(row,Exception):
                    _LOGGER.warning("Daily Brief task failed (%s)",type(row).__name__)
                    if not automatic and len(recipients)==1: raise row
                elif row is not None:
                    results.append(row)
            if results:
                statuses={r["status"] for r in results}
                self.changed(next(iter(statuses)) if len(statuses)==1 else "partial")
                self.prune()
                await self.save_meta()
            return {"status":self.status if results else "not_dispatched","results":results}
        finally:
            self._active.discard(task)

    async def dispatch_one(self,cfg,profile,recipient,automatic,prepared,day):
        key=self.key(profile["id"],recipient["id"],day.isoformat())
        if automatic and key in self._inflight: return
        if automatic: self._inflight.add(key)
        try:
            async with self._slots:
                return await self._dispatch_one(cfg,profile,recipient,automatic,prepared,day,key)
        finally:
            if automatic: self._inflight.discard(key)

    async def _dispatch_one(self,cfg,profile,recipient,automatic,prepared,day,key):
        now=dt_util.now()
        if self.closing or self.cfg!=cfg or now.date()!=day:
            if automatic: return
            raise HomeAssistantError("配置或日期已变化，请重新生成")
        effective=effective_profile(profile,recipient["id"])
        since=None
        failure={}
        deadline=None
        if automatic:
            if terminal_attempt(self.meta["attempts"].get(key)) or (profile["id"]==DEFAULT_PROFILE and self.meta.get("attempt_day")==day.isoformat()):
                return
            schedule=self.meta["schedule_seen"].get(self.key(profile["id"],recipient["id"],"schedule"),{})
            since=dt_util.parse_datetime(schedule.get("since",""))
            # Admission uses actual time, not the old tick timestamp.
            if not cfg["global_auto"] or not since or not due(effective,now,since): return
            failure=self.meta["generation_failures"].get(key,{})
            if failure.get("count",0)>=3 or (failure.get("time") and (now-dt_util.parse_datetime(failure["time"])).total_seconds()<300): return
            deadline=delivery_deadline(effective,now)
        trigger="catchup" if automatic and (now-schedule_window(effective,now)[0]).total_seconds()>=60 else "automatic" if automatic else "manual"
        record=dict(profile_id=profile["id"],recipient_id=recipient["id"],time=now.isoformat(),automatic=automatic,trigger=trigger,scheduled_time=effective["send_time"])
        async def finish(status,terminal=False):
            record["status"]=status
            self.meta["history"].append(record)
            if automatic and terminal: self.meta["attempts"][key]=status
            await self.save_meta()
            return record
        try:
            async with asyncio.timeout(90):
                brief=prepared if prepared is not None else await self.generate_one(cfg,profile,recipient)
            if self.closing or self.cfg!=cfg or dt_util.now().date()!=day:
                return await finish("cancelled")
            if not brief["message"]:
                if brief.get("weather_failed"):
                    raise HomeAssistantError("Weather data unavailable")
                return await finish("skipped_empty",terminal=True)
            if not self.hass.services.has_service(*(recipient["notification_action"].split(".",1) if recipient["channel"] in ("script","action") else ("notify","send_message"))):
                raise HomeAssistantError("Notification action is unavailable")
        except Exception:
            if automatic:
                self.meta["generation_failures"][key]={"count":failure.get("count",0)+1,"time":dt_util.now().isoformat()}
            return await finish("generation_failed")
        if self.closing or self.cfg!=cfg or dt_util.now().date()!=day:
            return await finish("cancelled")
        if automatic and (deadline-dt_util.now()).total_seconds()<1:
            return await finish("expired_before_dispatch")
        event_key=f"daily_brief|{key}" if automatic else f"daily_brief|manual|{uuid4().hex}"
        # Persist uncertain state before contacting transport.
        if automatic: self.meta["attempts"][key]="sending"
        record["status"]="sending"
        self.meta["history"].append(record)
        self.changed("sending")
        await self.save_meta()
        now=dt_util.now()
        ttl=int((deadline-now).total_seconds()) if automatic else (effective.get("valid_minutes") or 180)*60
        if self.closing or self.cfg!=cfg or now.date()!=day:
            status="cancelled"
        elif ttl<1:
            status="expired_before_dispatch"
        else:
            try:
                async with asyncio.timeout(120):
                    await self.deliver(brief,recipient,event_key,min(ttl,86400))
            except Exception as exc:
                status="delivery_unknown"
                _LOGGER.warning("Daily Brief notification action failed (%s)",type(exc).__name__)
            else:
                status="dispatched"
                self.meta["last_dispatched"]=dt_util.now().isoformat()
        if automatic: self.meta["attempts"][key]=status
        record["status"]=status
        self.changed(status)
        await self.save_meta()
        return record

    async def tick(self,now=None,*,startup=False):
        if self.closing: return
        cfg=self.cfg
        now=now or dt_util.now()
        if not cfg["global_auto"]: return
        candidates=[]
        for profile in cfg["profiles"]:
            if not profile["enabled"] or not profile["auto"]: continue
            for recipient in targets_for(cfg,profile):
                effective=effective_profile(profile,recipient["id"])
                key=self.key(profile["id"],recipient["id"],now.date().isoformat())
                if terminal_attempt(self.meta["attempts"].get(key)) or key in self._inflight: continue
                if due(effective,now,now.replace(hour=0,minute=0,second=0,microsecond=0)):
                    candidates.append((profile["id"],recipient["id"]))
        if candidates:
            await asyncio.gather(*(self.send(automatic=True,profile_id=p,recipient_id=r,trigger_at=now) for p,r in candidates),return_exceptions=True)
