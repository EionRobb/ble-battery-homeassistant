"""Short battery reads, with wake-up discovery and explicit stale state."""
import asyncio
from contextlib import suppress
from datetime import timedelta
import logging
import time

from homeassistant.components import bluetooth
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import DOMAIN, BATTERY_SERVICE, BATTERY_LEVEL, DEFAULT_INTERVAL
from .protocol import decode_battery
from .transport import connect_device

_LOGGER = logging.getLogger(__name__)


class BatteryCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        config = {**entry.data, **entry.options}
        super().__init__(hass, _LOGGER, name=entry.title, config_entry=entry,
                         update_interval=timedelta(seconds=config.get("poll_interval", DEFAULT_INTERVAL)))
        self.address = config["address"]
        self.source = config.get("source", "")
        self.last_success = None
        self.last_attempt = 0.0
        self.data = {}
        self.last_update_success = False
        self.entry = entry
        self._wake_task = None
        self._reads = set()

    @callback
    def advertisement(self, service_info, change):
        if (not self.last_update_success and time.monotonic() - self.last_attempt > 30
                and (self._wake_task is None or self._wake_task.done())):
            self._wake_task = self.entry.async_create_background_task(
                self.hass, self.async_request_refresh(), "BLE battery wake read")

    async def _async_update_data(self):
        task = asyncio.current_task()
        self._reads.add(task)
        try:
            return await self._read_data()
        finally:
            self._reads.discard(task)

    async def async_shutdown(self):
        await super().async_shutdown()
        for task in self._reads:
            task.cancel()
        if self._reads:
            await asyncio.gather(*self._reads, return_exceptions=True)

    async def _read_data(self):
        self.last_attempt = time.monotonic()
        try:
            async with connect_device(self.hass, self.address, self.name, self.source) as client:
                async with asyncio.timeout(25):
                    values = {}
                    stops = []
                    index = 0
                    try:
                        for service in sorted(client.services, key=lambda item: item.handle):
                            if service.uuid.lower() != BATTERY_SERVICE:
                                continue
                            for characteristic in sorted(service.characteristics, key=lambda item: item.handle):
                                if characteristic.uuid.lower() != BATTERY_LEVEL:
                                    continue
                                index += 1
                                key = f"battery_{index}"
                                values[key] = None
                                if "read" in characteristic.properties:
                                    try:
                                        raw = await client.read_gatt_char(characteristic)
                                        values[key] = decode_battery(bytes(raw))
                                    except Exception as exc:
                                        _LOGGER.debug("Battery read failed: %s", exc)
                                if "notify" in characteristic.properties:
                                    def notification(_sender, raw, key=key):
                                        with suppress(ValueError):
                                            values[key] = decode_battery(bytes(raw))
                                    try:
                                        await client.start_notify(characteristic, notification)
                                        stops.append(characteristic)
                                    except Exception as exc:
                                        _LOGGER.debug("Battery notification unavailable: %s", exc)
                        if stops:
                            await asyncio.sleep(1)
                    finally:
                        for characteristic in stops:
                            with suppress(Exception):
                                async with asyncio.timeout(3):
                                    await client.stop_notify(characteristic)
                    if not values:
                        raise ValueError("No standard Battery Level characteristic found")
                    if not any(value is not None for value in values.values()):
                        raise ValueError("Battery characteristics supplied no readable value or notification")
                    self.last_success = dt_util.utcnow()
                    return values
        except Exception as exc:
            raise UpdateFailed(str(exc)) from exc
