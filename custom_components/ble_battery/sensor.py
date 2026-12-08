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


class LastReadingSensor(CoordinatorEntity, SensorEntity):
    """Publish only successful measurements, retaining each field's read time."""

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self.key = key
        self._reading = None
        self._reading_attributes = {}
        self._capture_reading()

    def _capture_reading(self):
        data = self.coordinator.data or {}
        if not self.coordinator.last_update_success or data.get(self.key) is None:
            return False
        self._reading = data[self.key]
        self._reading_attributes = {
            "last_successful_read": self.coordinator.last_success,
            "bluetooth_source": self.coordinator.source or "automatic",
        }
        if self.key == "gev_status":
            self._reading_attributes.update({key: data[key] for key in
                ("gev_packet", "gev_error") if key in data})
        return True

    @callback
    def _handle_coordinator_update(self):
        if self._capture_reading():
            self.async_write_ha_state()

    @property
    def available(self):
        return self._reading is not None

    @property
    def native_value(self):
        return self._reading

    @property
    def extra_state_attributes(self):
        return self._reading_attributes


class BatterySensor(LastReadingSensor):
    _attr_has_entity_name = True
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator, key)
        self._attr_unique_id = f"ble_battery_{coordinator.address}_{key}"
        self._attr_name = "Battery" if key == "battery_1" else f"Battery {key.split('_')[-1]}"
        self._attr_device_info = DeviceInfo(connections={(CONNECTION_BLUETOOTH, coordinator.address)}, name=entry.title)

