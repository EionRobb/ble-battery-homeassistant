"""One entity for each standard Battery Level characteristic."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.core import callback


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    added = set()

    @callback
    def add_batteries():
        keys = set(coordinator.data or {}) | {"battery_1"}
        new = sorted(keys - added)
        async_add_entities(BatterySensor(coordinator, entry, key) for key in new)
        added.update(new)

    add_batteries()
    entry.async_on_unload(coordinator.async_add_listener(add_batteries))


class BatterySensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self.key = key
        self._attr_unique_id = f"ble_battery_{coordinator.address}_{key}"
        self._attr_name = "Battery" if key == "battery_1" else f"Battery {key.split('_')[-1]}"
        self._attr_device_info = DeviceInfo(connections={(CONNECTION_BLUETOOTH, coordinator.address)}, name=entry.title)

    @property
    def available(self):
        return super().available and (self.coordinator.data or {}).get(self.key) is not None

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get(self.key)

    @property
    def extra_state_attributes(self):
        return {"last_successful_read": self.coordinator.last_success,
                "bluetooth_source": self.coordinator.source or "automatic"}
