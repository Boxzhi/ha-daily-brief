"""Expose only operational metadata, never user settings or message content."""
from .const import DOMAIN
async def async_get_config_entry_diagnostics(hass,entry):
    runtime=hass.data[DOMAIN].get(entry.entry_id)
    return {"version":entry.version,"status":runtime.status if runtime else "not_loaded"}
