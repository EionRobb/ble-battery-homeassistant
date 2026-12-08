# BLE Battery for Home Assistant

Battery percentage sensors for Bluetooth devices that use the standard Battery Service. Works across brands without a device whitelist, using Home Assistant Bluetooth or an active ESPHome Bluetooth proxy.

## Install

Requires Home Assistant 2026.12 or newer and a Bluetooth adapter or active Bluetooth proxy.

[![Add BLE Battery to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=EionRobb&repository=ble-battery-homeassistant&category=integration)

1. Click the button, add the repository if prompted, and install **BLE Battery**.
2. Restart Home Assistant.
3. Click the button below, or go to **Settings → Devices & services → Add integration → BLE Battery**.

[![Add BLE Battery integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ble_battery)

## Configure

Turn on your device, then enter:

- **Device Bluetooth address:** the address shown by a Bluetooth scanner, such as `AA:BB:CC:DD:EE:FF`.
- **Device name:** a name of your choice.
- **Bluetooth source address:** leave blank for automatic selection, or enter a proxy's Bluetooth address to use that proxy.
- **Polling interval:** how often to read the battery, in seconds. The default is `300` (five minutes).

Use **Refresh battery** for an immediate reading. Connection and polling settings can be changed from the integration's options.

The integration connects briefly to read the battery. Devices must be awake and in range for new readings. When a device cannot be reached, its last successful reading and read time stay unchanged. Devices with proprietary battery services need a device-specific integration.
