"""Opt-in generic Battery Service configuration."""
import re

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.components import bluetooth

from .const import DOMAIN, DEFAULT_INTERVAL


def schema(defaults):
    return vol.Schema({
        vol.Required("address", default=defaults.get("address", "")): str,
        vol.Required("name", default=defaults.get("name", "BLE battery")): str,
        vol.Optional("source", default=defaults.get("source", "")): str,
        vol.Required("poll_interval", default=defaults.get("poll_interval", DEFAULT_INTERVAL)): vol.All(vol.Coerce(int), vol.Range(min=30, max=86400)),
    })


def normalize(data):
    result = dict(data)
    result["address"] = result["address"].strip().upper()
    result["source"] = result.get("source", "").strip().upper()
    result["name"] = result["name"].strip() or "BLE battery"
    mac = r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}"
    if not re.fullmatch(mac, result["address"]):
        raise ValueError("invalid_address")
    if result["source"] and not re.fullmatch(mac, result["source"]):
        raise ValueError("invalid_source")
    return result


class BatteryFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self.defaults = {}

    async def async_step_bluetooth(self, discovery_info):
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        self.defaults = {"address": discovery_info.address, "name": discovery_info.name.strip(" \x00")}
        return await self.async_step_user()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                data = normalize(user_input)
            except ValueError as exc:
                errors["base"] = str(exc)
            else:
                await self.async_set_unique_id(data["address"])
                self._abort_if_unique_id_configured()
                # Device can be asleep during setup. Service support is checked on
                # the first connection and never inferred from a manufacturer list.
                return self.async_create_entry(title=data["name"], data=data)
        return self.async_show_form(step_id="user", data_schema=schema(user_input or self.defaults), errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BatteryOptionsFlow()


class BatteryOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            defaults = {**self.config_entry.data, **user_input}
            try:
                data = normalize(defaults)
            except ValueError as exc:
                errors["base"] = str(exc)
            else:
                return self.async_create_entry(title="", data={k: data[k] for k in ("source", "poll_interval")})
        defaults = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Optional("source", default=defaults.get("source", "")): str,
            vol.Required("poll_interval", default=defaults.get("poll_interval", DEFAULT_INTERVAL)): vol.All(vol.Coerce(int), vol.Range(min=30,max=86400)),
        }), errors=errors)
