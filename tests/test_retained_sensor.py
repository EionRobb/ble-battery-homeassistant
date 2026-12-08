"""Missing reads must not overwrite measurements or their timestamps."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator
        self.async_write_ha_state = Mock()


def module(name, **members):
    value = ModuleType(name)
    value.__dict__.update(members)
    return value


base = Path(__file__).parents[2]
stubs = {
    "homeassistant.components.sensor": module("sensor", SensorEntity=type("SensorEntity", (), {}),
        SensorDeviceClass=SimpleNamespace(BATTERY="battery", POWER="power", SPEED="speed", DISTANCE="distance", TIMESTAMP="timestamp"),
        SensorStateClass=SimpleNamespace(MEASUREMENT="measurement")),
    "homeassistant.helpers.update_coordinator": module("coordinator", CoordinatorEntity=CoordinatorEntity),
    "homeassistant.helpers.device_registry": module("registry", CONNECTION_BLUETOOTH="bluetooth", DeviceInfo=dict),
    "homeassistant.core": module("core", callback=lambda fn: fn),
    "homeassistant.const": module("const", EntityCategory=SimpleNamespace(DIAGNOSTIC="diagnostic")),
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


with patch.dict(sys.modules, stubs):
    battery = load("retained_battery_sensor", base / "ble-battery-homeassistant/custom_components/ble_battery/sensor.py")
    with patch.dict(sys.modules, {"custom_components.ble_battery.sensor": battery}):
        giant = load("retained_giant_sensor", base / "giant-ebike-homeassistant/custom_components/giant_ebike/sensor.py")


class RetainedReadingTests(unittest.TestCase):
    def test_both_integrations_skip_failed_and_missing_reads(self):
        for kind in ("battery", "giant"):
            with self.subTest(kind=kind):
                key = "battery_1" if kind == "battery" else "speed_kmh"
                coordinator = SimpleNamespace(data={key: 69}, last_success="first", last_update_success=True,
                    source="proxy", address="AA")
                entry = SimpleNamespace(title="bike", runtime_data=coordinator)
                sensor = battery.BatterySensor(coordinator, entry, key) if kind == "battery" else giant.GiantSensor(
                    entry, (key, "Speed", "km/h", "speed", False))
                coordinator.last_update_success = False
                coordinator.data = {}
                sensor._handle_coordinator_update()
                self.assertTrue(sensor.available)
                self.assertEqual(sensor.native_value, 69)
                self.assertEqual(sensor.extra_state_attributes["last_successful_read"], "first")
                sensor.async_write_ha_state.assert_not_called()
                # A successful read of a different field must not refresh this one.
                coordinator.last_update_success = True
                coordinator.data = {"other": 1, key: None}
                coordinator.last_success = "second"
                sensor._handle_coordinator_update()
                self.assertEqual(sensor.extra_state_attributes["last_successful_read"], "first")
                sensor.async_write_ha_state.assert_not_called()
                coordinator.data = {key: 0}
                sensor._handle_coordinator_update()
                self.assertEqual(sensor.native_value, 0)
                self.assertEqual(sensor.extra_state_attributes["last_successful_read"], "second")
                sensor.async_write_ha_state.assert_called_once()

    def test_no_value_is_invented_before_first_success(self):
        coordinator = SimpleNamespace(data={}, last_success=None, last_update_success=False, source="", address="AA")
        sensor = battery.BatterySensor(coordinator, SimpleNamespace(title="device"), "battery_1")
        sensor._handle_coordinator_update()
        self.assertFalse(sensor.available)
        self.assertIsNone(sensor.native_value)
        sensor.async_write_ha_state.assert_not_called()
