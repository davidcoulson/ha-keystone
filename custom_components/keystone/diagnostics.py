"""Diagnostics support for Keystone."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import KeystoneConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KeystoneConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (the status API returns no credentials)."""
    # runtime_data is missing when setup failed or the entry is unloaded
    coordinator = getattr(entry, "runtime_data", None)
    return {
        "entry": dict(entry.data),
        "options": dict(entry.options),
        "data": asdict(coordinator.data) if coordinator and coordinator.data else None,
    }
