"""Generic Bluetooth SIG Battery Service integration."""
from homeassistant.components import bluetooth
from homeassistant.const import Platform

from .coordinator import BatteryCoordinator


async def async_setup(hass, config):
    return True


async def async_setup_entry(hass, entry):
    coordinator = BatteryCoordinator(hass, entry)
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR, Platform.BUTTON])
    entry.async_on_unload(bluetooth.async_register_callback(
        hass, coordinator.advertisement, {"address": coordinator.address, "connectable": True},
        bluetooth.BluetoothScanningMode.PASSIVE))
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    entry.async_create_background_task(hass, coordinator.async_request_refresh(), "Initial BLE battery read")
    return True


async def _options_updated(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR, Platform.BUTTON])
