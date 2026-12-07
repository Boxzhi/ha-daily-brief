"""Scheduling and delivery. Only metadata is persisted."""
import asyncio
from datetime import time
import logging
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from .const import DOMAIN, settings
from .formatter import render
from .weather import fetch_weather

_LOGGER = logging.getLogger(__name__)

class BriefRuntime:
    def __init__(self,hass,entry):
        self.hass,self.entry=hass,entry
        self.store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}")
        self.meta={}
        self.lock=asyncio.Lock()
        self.status="idle"

    @property
    def cfg(self): return settings(self.entry)

    @property
    def signal(self): return f"{DOMAIN}_{self.entry.entry_id}"

    async def load(self):
        self.meta=await self.store.async_load() or {}
        self.status=self.meta.get("status","idle")
        if self.status=="sending": self.status="delivery_unknown"

    def changed(self,status):
        self.status=status
        async_dispatcher_send(self.hass,self.signal)

    async def generate(self):
        cfg=self.cfg
        today=dt_util.now().date()
        weather=await fetch_weather(self.hass,cfg,today) if any(k in cfg["modules"] for k in ("weather","alerts","advice")) else None
        message=render(today,weather,cfg)
        self.meta["last_generated"]=dt_util.now().isoformat()
        await self.store.async_save(self.meta)
        async_dispatcher_send(self.hass,self.signal)
        return {"title":cfg["title"],"message":message}

    async def preview(self):
        async with self.lock:
            return await self.generate()

    async def deliver(self, brief):
        cfg=self.cfg
        channel=cfg["channel"]
        if channel=="none": raise HomeAssistantError("Notification channel is not configured")
        data=dict(cfg.get("notification_data",{}))
        if channel=="entity":
            domain,service="notify","send_message"
            data["message"]=brief["message"]
            if cfg.get("include_title",True): data["title"]=brief["title"]
            target={"entity_id":cfg["notify_entities"]}
        else:
            domain,service=cfg["notification_action"].split(".",1)
            data[cfg.get("message_field","message")]=brief["message"]
            if cfg.get("title_field","title"):
                data[cfg.get("title_field","title")]=brief["title"]
            target=None
        if not self.hass.services.has_service(domain,service):
            raise HomeAssistantError("Notification action is unavailable")
        await self.hass.services.async_call(domain,service,data,target=target,blocking=True)

    async def send(self,automatic=False):
        async with self.lock:
            today=dt_util.now().date().isoformat()
            if automatic and self.meta.get("attempt_day")==today:
                return
            if self.cfg["channel"]=="none":
                self.changed("not_configured")
                if not automatic: raise HomeAssistantError("Configure a notification channel first")
                return
            try:
                brief=await self.generate()
                if not brief["message"]: raise HomeAssistantError("No enabled message content")
            except Exception as exc:
                self.changed("generation_failed")
                _LOGGER.warning("Daily Brief generation failed (%s)",type(exc).__name__)
                if not automatic: raise HomeAssistantError("Daily Brief generation failed") from None
                return
            # Persist before invoking external service. Ambiguous outcomes are never auto-retried.
            self.meta.update(attempt_day=today,status="sending")
            await self.store.async_save(self.meta)
            self.changed("sending")
            try:
                await self.deliver(brief)
            except Exception as exc:
                self.meta["status"]="delivery_unknown"
                await self.store.async_save(self.meta)
                self.changed("delivery_unknown")
                _LOGGER.warning("Daily Brief notification action failed (%s)",type(exc).__name__)
                if not automatic: raise HomeAssistantError("Notification action failed; verify recipient before retrying") from None
                return
            self.meta.update(last_dispatched=dt_util.now().isoformat(),status="dispatched")
            await self.store.async_save(self.meta)
            self.changed("dispatched")

    async def tick(self,now=None,*,startup=False):
        cfg=self.cfg
        now=dt_util.now()
        if not cfg["auto"] or str(now.weekday()) not in cfg["weekdays"] or cfg["channel"]=="none":
            return
        current=now.time().replace(second=0,microsecond=0)
        start=time.fromisoformat(cfg["send_time"]).replace(second=0)
        end=time.fromisoformat(cfg["catchup_until"]).replace(second=0)
        if current==start or (cfg["catchup"] and start<current<=end and (current.minute%5==0 or startup)):
            await self.send(automatic=True)
