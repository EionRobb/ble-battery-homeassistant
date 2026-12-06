"""Offline boundary and concurrency checks; HA runtime is verified separately."""
import asyncio
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).parents[1] / "custom_components" / "ble_battery"


def load(name):
    spec = importlib.util.spec_from_file_location(f"battery_test.{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


package = ModuleType("battery_test")
package.__path__ = [str(ROOT)]
sys.modules["battery_test"] = package
load("const")
protocol = load("protocol")
bluetooth = ModuleType("homeassistant.components.bluetooth")
components = ModuleType("homeassistant.components")
components.bluetooth = bluetooth
ha = ModuleType("homeassistant")
ha.components = components
connector = ModuleType("bleak_retry_connector")
connector.BleakClientWithServiceCache = object
connector.establish_connection = AsyncMock()
for name, module in (("homeassistant",ha),("homeassistant.components",components),
                     ("homeassistant.components.bluetooth",bluetooth),("bleak_retry_connector",connector)):
    sys.modules[name] = module
transport = load("transport")


class BatteryTests(unittest.TestCase):
    def test_standard_and_reserved_values(self):
        self.assertEqual(protocol.decode_battery(bytes.fromhex("45")), 69)
        for percentage in (0,100):
            self.assertEqual(protocol.decode_battery(bytes([percentage])), percentage)
        for bad in (b"", b"\x65", b"\xff", b"\x45\x00"):
            with self.assertRaises(ValueError):
                protocol.decode_battery(bad)


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = SimpleNamespace(data={})
        self.client = SimpleNamespace(disconnect=AsyncMock())
        connector.establish_connection.reset_mock()
        connector.establish_connection.return_value = self.client
        bluetooth.async_ble_device_from_address = lambda *a, **kw: object()

    async def test_strict_proxy_does_not_fall_back(self):
        bluetooth.async_scanner_devices_by_address = lambda *a, **kw: [
            SimpleNamespace(scanner=SimpleNamespace(source="OTHER"),ble_device=object())]
        with self.assertRaises(ConnectionError):
            async with transport.connect_device(self.hass,"AA","name","GARAGE"):
                self.fail("A different proxy must not be used")
        connector.establish_connection.assert_not_awaited()

    async def test_cross_integration_serialization(self):
        active = 0
        maximum = 0
        async def operation():
            nonlocal active, maximum
            async with transport.connect_device(self.hass,"AA","name"):
                active += 1
                maximum = max(maximum,active)
                await asyncio.sleep(0.01)
                active -= 1
        await asyncio.gather(operation(),operation())
        self.assertEqual(maximum,1)
        self.assertEqual(self.client.disconnect.await_count,2)

    async def test_selected_source_controls_actual_backend(self):
        selected = SimpleNamespace(scanner=SimpleNamespace(source="GARAGE"), ble_device=object())
        other = SimpleNamespace(scanner=SimpleNamespace(source="OTHER"), ble_device=object())
        bluetooth.async_scanner_devices_by_address = lambda *a, **kw: [other, selected]
        wrapper = ModuleType("habluetooth")
        class FakeWrapper:
            def _async_get_best_available_backend_and_device(self, manager):
                raise AssertionError("Automatic selection must be overridden")
            def _async_get_backend_for_ble_device(self, manager, scanner, device):
                self.chosen = scanner.source
                return scanner.source
        wrapper.HaBleakClientWrapper = FakeWrapper
        sys.modules["habluetooth"] = wrapper
        async def establish(cls, *a, **kw):
            instance = cls()
            self.assertEqual(instance._async_get_best_available_backend_and_device(None), "GARAGE")
            return self.client
        connector.establish_connection.side_effect = establish
        try:
            async with transport.connect_device(self.hass, "AA", "name", "GARAGE"):
                pass
        finally:
            connector.establish_connection.side_effect = None

    async def test_cancellation_disconnects_and_releases_lock(self):
        entered = asyncio.Event()
        async def operation():
            async with transport.connect_device(self.hass,"AA","name"):
                entered.set()
                await asyncio.Event().wait()
        task = asyncio.create_task(operation())
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.client.disconnect.assert_awaited_once()
        self.assertFalse(transport.device_lock(self.hass,"AA").locked())


if __name__ == "__main__":
    unittest.main()
