"""The Keystone virtual AI Port integration."""

from __future__ import annotations

from homeassistant.const import CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import hot_reload
from .client import KeystoneClient
from .const import DEFAULT_VERIFY_SSL
from .coordinator import KeystoneConfigEntry, KeystoneCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: KeystoneConfigEntry) -> bool:
    """Set up Keystone from a config entry."""
    hot_reload.async_register(hass)
    session = async_get_clientsession(
        hass, verify_ssl=entry.data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
    )
    coordinator = KeystoneCoordinator(hass, entry, KeystoneClient(session, entry.data[CONF_URL]))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hot_reload.async_setup_entry_done(hass)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: KeystoneConfigEntry) -> None:
    """Reload when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: KeystoneConfigEntry) -> bool:
    """Unload a config entry."""
    if ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hot_reload.unload_entry_done(hass, entry)
    return ok


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: KeystoneConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Allow removing a camera from the UI once it is no longer paired."""
    coordinator = getattr(entry, "runtime_data", None)
    paired = coordinator.data.cameras if coordinator and coordinator.data else {}
    return not any(
        domain == "keystone" and (ident in paired or ident == entry.unique_id)
        for domain, ident in device.identifiers
    )
