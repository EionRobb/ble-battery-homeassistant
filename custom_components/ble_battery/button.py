"""Refresh a sleeping device once it is switched on."""
from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RefreshButton(entry)])


class RefreshButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "Refresh battery"
    _attr_icon = "mdi:refresh"

    def __init__(self, entry):
        self.coordinator = entry.runtime_data
        self._attr_unique_id = f"ble_battery_{self.coordinator.address}_refresh"
        self._attr_device_info = DeviceInfo(connections={(CONNECTION_BLUETOOTH, self.coordinator.address)})

    async def async_press(self):
        await self.coordinator.async_request_refresh()
