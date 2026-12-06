"""Redacted battery integration diagnostics."""
from homeassistant.components.diagnostics import async_redact_data


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    error = "" if coordinator.last_update_success else str(coordinator.last_exception or "")
    for value in (coordinator.address, coordinator.source):
        if value:
            error = error.replace(value, "[redacted]")
    return async_redact_data({"config": {**entry.data, **entry.options},
        "last_error": error,
        "last_update_success": coordinator.last_update_success,
        "last_success": str(coordinator.last_success), "batteries": coordinator.data}, {"address", "source"})
