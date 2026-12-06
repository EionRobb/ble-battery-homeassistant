"""Share Home Assistant's BLE adapters and serialize access to one device."""
import asyncio
from contextlib import asynccontextmanager, suppress

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth

from .const import LOCKS_KEY


def device_lock(hass, address):
    """The Giant integration uses this same lock, even with separate entries."""
    return hass.data.setdefault(LOCKS_KEY, {}).setdefault(address.upper(), asyncio.Lock())


def select_device(hass, address, source=""):
    """Resolve through HA; a configured source is a strict adapter preference."""
    if source:
        for candidate in bluetooth.async_scanner_devices_by_address(hass, address, connectable=True):
            if candidate.scanner.source.upper() == source.upper():
                return candidate.ble_device
        raise ConnectionError(f"Device is not visible through Bluetooth adapter {source}")
    device = bluetooth.async_ble_device_from_address(hass, address, connectable=True)
    if device is None:
        raise ConnectionError("Device is not currently visible through a connectable Bluetooth adapter")
    return device


@asynccontextmanager
async def connect_device(hass, address, name, source=""):
    """Use HA's proxy backend, a bounded connection, and reliable cleanup."""
    async with device_lock(hass, address):
        client = None
        try:
            device = select_device(hass, address, source)
            client_class = BleakClientWithServiceCache
            if source:
                from habluetooth import HaBleakClientWrapper

                class SourceClient(HaBleakClientWrapper):
                    # HA's wrapper otherwise discards the supplied BLEDevice and
                    # chooses its own best adapter. Isolate this internal hook.
                    def _async_get_best_available_backend_and_device(self, manager):
                        for candidate in bluetooth.async_scanner_devices_by_address(
                            hass, address, connectable=True
                        ):
                            if candidate.scanner.source.upper() == source.upper():
                                backend = self._async_get_backend_for_ble_device(
                                    manager, candidate.scanner, candidate.ble_device
                                )
                                if backend is not None:
                                    return backend
                        raise ConnectionError("Configured Bluetooth adapter has no available path")

                if not hasattr(HaBleakClientWrapper, "_async_get_best_available_backend_and_device"):
                    raise ConnectionError("This HA Bluetooth version cannot enforce adapter selection")
                client_class = SourceClient
            async with asyncio.timeout(35):
                client = await establish_connection(
                    client_class, device, name, max_attempts=2,
                    ble_device_callback=lambda: select_device(hass, address, source),
                )
            yield client
        finally:
            if client is not None:
                with suppress(Exception):
                    async with asyncio.timeout(12):
                        await client.disconnect()
