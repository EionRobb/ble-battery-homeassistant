"""Regression tests for partial reads and cancellation while subscribed."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from test_protocol_transport import load

core = ModuleType("homeassistant.core")
core.callback = lambda fn: fn
helpers = ModuleType("homeassistant.helpers")
updates = ModuleType("homeassistant.helpers.update_coordinator")


class DataUpdateCoordinator:
    def __init__(self, hass, logger, **kwargs):
        self.hass = hass
        self.name = kwargs["name"]

    async def async_shutdown(self):
        pass


updates.DataUpdateCoordinator = DataUpdateCoordinator
updates.UpdateFailed = type("UpdateFailed", (Exception,), {})
util = ModuleType("homeassistant.util")
util.dt = SimpleNamespace(utcnow=lambda: datetime.now(timezone.utc))
for key, value in (("homeassistant.core", core), ("homeassistant.helpers", helpers),
                   ("homeassistant.helpers.update_coordinator", updates), ("homeassistant.util", util)):
    sys.modules[key] = value
module = load("coordinator")


class CoordinatorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.entry = SimpleNamespace(data={"address": "AA"}, options={}, title="test")
        self.coordinator = module.BatteryCoordinator(SimpleNamespace(), self.entry)
        self.chars = [SimpleNamespace(handle=i, uuid=module.BATTERY_LEVEL, properties=["read"]) for i in (1, 2)]
        self.client = SimpleNamespace(
            services=[SimpleNamespace(handle=1, uuid=module.BATTERY_SERVICE, characteristics=self.chars)],
            read_gatt_char=AsyncMock(side_effect=[b"\x45", b"\xff"]),
            start_notify=AsyncMock(), stop_notify=AsyncMock())

        @asynccontextmanager
        async def connect(*args):
            yield self.client
        module.connect_device = connect

    async def test_invalid_second_battery_keeps_valid_first(self):
        self.assertEqual(await self.coordinator._async_update_data(), {"battery_1": 69, "battery_2": None})

    async def test_cancelled_read_unsubscribes_and_shutdown_finishes(self):
        self.chars[0].properties.append("notify")
        entered = asyncio.Event()

        async def reading(characteristic):
            if characteristic.handle == 2:
                entered.set()
                await asyncio.Event().wait()
            return b"\x45"

        self.client.read_gatt_char.side_effect = reading
        # Even a stalled unsubscribe must not hold the device forever.
        self.client.stop_notify.side_effect = lambda *a: None
        async def stalled(*args):
            await asyncio.Event().wait()
        self.client.stop_notify.side_effect = stalled
        task = asyncio.create_task(self.coordinator._async_update_data())
        await entered.wait()
        async with asyncio.timeout(5):
            await self.coordinator.async_shutdown()
        self.assertTrue(task.cancelled())
        self.client.stop_notify.assert_awaited_once_with(self.chars[0])
        self.assertFalse(self.coordinator._reads)
