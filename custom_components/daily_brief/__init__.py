"""Daily Brief integration."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.start import async_at_start
from homeassistant.helpers.storage import Store
from .const import DOMAIN, settings
from .profiles import migrate
from .runtime import BriefRuntime
from .panel import setup_panel, register_panel, remove_panel

PLATFORMS=["sensor","button"]

async def async_setup(hass,config):
    await setup_panel(hass)
    return True

async def async_migrate_entry(hass,entry):
    if entry.version>4:
        return False
    if entry.version<4:
        backup=Store(hass,1,f"{DOMAIN}.{entry.entry_id}.pre_v030")
        if await backup.async_load() is None:
            old_meta=await Store(hass,1,f"{DOMAIN}.{entry.entry_id}").async_load()
            await backup.async_save({"version":entry.version,"data":dict(entry.data),"options":dict(entry.options),"runtime":old_meta})
        cfg=migrate(settings(entry))
        hass.config_entries.async_update_entry(entry,options=cfg,version=4)
    return True

async def async_setup_entry(hass:HomeAssistant,entry:ConfigEntry):
    runtime=BriefRuntime(hass,entry)
    await runtime.load()
    hass.data.setdefault(DOMAIN,{})[entry.entry_id]=runtime
    async def admin(call):
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            if not user or not user.is_admin:
                raise HomeAssistantError("Administrator required")
    async def generate(call):
        await admin(call)
        return await runtime.preview(call.data.get("profile_id"),call.data.get("recipient_id"))
    async def send(call):
        await admin(call)
        await runtime.send(profile_id=call.data.get("profile_id"),recipient_id=call.data.get("recipient_id"))
    hass.services.async_register(DOMAIN,"generate",generate,supports_response=SupportsResponse.ONLY)
    hass.services.async_register(DOMAIN,"send",send)
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    entry.async_on_unload(async_track_time_change(hass,runtime.tick,second=0))
    async def started(_hass):
        await runtime.tick(startup=True)
    entry.async_on_unload(async_at_start(hass,started))
    entry.async_on_unload(entry.add_update_listener(reload_entry))
    register_panel(hass)
    return True

async def reload_entry(hass,entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass,entry):
    runtime=hass.data[DOMAIN][entry.entry_id]
    runtime.closing=True
    await runtime.drain()
    async with runtime.lock:
        if not await hass.config_entries.async_unload_platforms(entry,PLATFORMS):
            runtime.closing=False
            return False
    hass.services.async_remove(DOMAIN,"generate")
    hass.services.async_remove(DOMAIN,"send")
    hass.data[DOMAIN].pop(entry.entry_id,None)
    return True

async def async_remove_entry(hass,entry):
    remove_panel(hass)
