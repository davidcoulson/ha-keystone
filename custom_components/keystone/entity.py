"""Base entities for Keystone."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from homeassistant.const import CONF_URL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KeystoneCamera, KeystoneConfigEntry, KeystoneCoordinator


class KeystoneEntity(CoordinatorEntity[KeystoneCoordinator]):
    """An entity on the Keystone AI Port device."""

    _attr_has_entity_name = True
    # Entities other than "reachable" go unavailable while Keystone does not answer.
    _requires_server = True

    def __init__(self, coordinator: KeystoneCoordinator, key: str) -> None:
        """Initialise the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            connections={(CONNECTION_NETWORK_MAC, format_mac(entry.unique_id))},
            name="Keystone AI Port",
            manufacturer="Keystone",
            model="Virtual AI Port",
            sw_version=coordinator.data.version,
            configuration_url=entry.data[CONF_URL],
        )

    @property
    def available(self) -> bool:
        """Return True when Keystone answers (if the entity needs it)."""
        return super().available and (self.coordinator.data.reachable or not self._requires_server)


def _registry_name(hass: HomeAssistant, mac: str) -> str | None:
    """Name of another integration's device with this MAC, preferring UniFi Protect's."""
    conn = (CONNECTION_NETWORK_MAC, format_mac(mac))
    devices = [d for d in dr.async_get(hass).devices.values() if conn in d.connections]

    def _is_protect(device: dr.DeviceEntry) -> bool:
        entries = (hass.config_entries.async_get_entry(i) for i in device.config_entries)
        return any(e is not None and e.domain == "unifiprotect" for e in entries)

    for device in sorted(devices, key=_is_protect, reverse=True):
        if name := device.name_by_user or device.name:
            return name
    return None


class KeystoneCameraEntity(CoordinatorEntity[KeystoneCoordinator]):
    """An entity about one paired camera, on its own device under the AI Port.

    No MAC connection: that would merge into the camera's UniFi Protect device and rename it.
    """

    _attr_has_entity_name = True

    def __init__(self, coordinator: KeystoneCoordinator, mac: str, key: str) -> None:
        """Initialise the entity."""
        super().__init__(coordinator)
        self._mac = mac
        cam = coordinator.data.cameras[mac]
        self._attr_translation_key = f"camera_{key}"
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            name=cam.name or _registry_name(coordinator.hass, mac) or f"Camera {format_mac(mac)}",
            manufacturer="Keystone",
            model="Camera paired with the AI Port",
            via_device=(DOMAIN, coordinator.config_entry.unique_id),
        )

    @property
    def camera(self) -> KeystoneCamera | None:
        """Return this camera's data, or None when it is no longer paired."""
        return self.coordinator.data.cameras.get(self._mac)

    @property
    def available(self) -> bool:
        """Return True while Keystone answers and the camera is still paired."""
        return super().available and self.camera is not None


def add_camera_entities(
    entry: KeystoneConfigEntry,
    add_entities: Callable[[Iterable[Entity]], None],
    factory: Callable[[KeystoneCoordinator, str], Iterable[Entity]],
) -> None:
    """Add entities for paired cameras now and whenever a new one appears."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = [mac for mac in coordinator.data.cameras if mac not in known]
        if new:
            known.update(new)
            add_entities([e for mac in new for e in factory(coordinator, mac)])

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))
