"""Manual dispatch button."""
from homeassistant.components.button import ButtonEntity
from .const import DOMAIN

async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([SendButton(hass.data[DOMAIN][entry.entry_id])])

class SendButton(ButtonEntity):
    _attr_name="Daily Brief send"
    _attr_icon="mdi:send"
    def __init__(self,runtime):
        self.runtime=runtime
        self._attr_unique_id=f"{runtime.entry.entry_id}_send"
    async def async_press(self):
        await self.runtime.send()
