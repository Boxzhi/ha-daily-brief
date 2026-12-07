"""Metadata sensors; no message or family details."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util
from .const import DOMAIN

async def async_setup_entry(hass,entry,async_add_entities):
    runtime=hass.data[DOMAIN][entry.entry_id]
    async_add_entities([BriefSensor(runtime,k) for k in ("status","last_generated","last_dispatched")])

class BriefSensor(SensorEntity):
    _attr_should_poll=False
    _attr_has_entity_name=True
    def __init__(self,runtime,key):
        self.runtime,self.key=runtime,key
        self._attr_unique_id=f"{runtime.entry.entry_id}_{key}"
        self._attr_name=f"Daily Brief {key.replace('_',' ')}"
        if key!="status": self._attr_device_class=SensorDeviceClass.TIMESTAMP
    @property
    def native_value(self):
        if self.key=="status": return self.runtime.status
        value=self.runtime.meta.get(self.key)
        return dt_util.parse_datetime(value) if value else None
    async def async_added_to_hass(self):
        self.async_on_remove(async_dispatcher_connect(self.hass,self.runtime.signal,self.async_write_ha_state))
