"""Binary sensors for Keystone."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import KeystoneCamera, KeystoneConfigEntry, KeystoneCoordinator, KeystoneData
from .entity import KeystoneCameraEntity, KeystoneEntity, add_camera_entities


@dataclass(frozen=True, kw_only=True)
class KeystoneBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a Keystone AI Port binary sensor."""

    value_fn: Callable[[KeystoneData], bool | None]
    requires_server: bool = True


@dataclass(frozen=True, kw_only=True)
class KeystoneCameraBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a per-camera binary sensor."""

    value_fn: Callable[[KeystoneCamera], bool | None]


BINARY_SENSORS: tuple[KeystoneBinarySensorDescription, ...] = (
    KeystoneBinarySensorDescription(
        key="reachable",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.reachable,
        requires_server=False,
    ),
    KeystoneBinarySensorDescription(
        key="protect_connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value_fn=lambda d: d.connected,
    ),
)

CAMERA_BINARY_SENSORS: tuple[KeystoneCameraBinarySensorDescription, ...] = (
    KeystoneCameraBinarySensorDescription(
        key="relay",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda c: c.relay_running,
    ),
    KeystoneCameraBinarySensorDescription(
        key="hw_decode",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda c: c.hw_decode,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KeystoneConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(KeystoneBinarySensor(coordinator, desc) for desc in BINARY_SENSORS)

    def _camera_entities(coord: KeystoneCoordinator, mac: str):
        return [KeystoneCameraBinarySensor(coord, mac, desc) for desc in CAMERA_BINARY_SENSORS]

    add_camera_entities(entry, async_add_entities, _camera_entities)


class KeystoneBinarySensor(KeystoneEntity, BinarySensorEntity):
    """A Keystone AI Port binary sensor."""

    entity_description: KeystoneBinarySensorDescription

    def __init__(self, coordinator, description: KeystoneBinarySensorDescription) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._requires_server = description.requires_server

    @property
    def is_on(self) -> bool | None:
        """Return the state."""
        return self.entity_description.value_fn(self.coordinator.data)


class KeystoneCameraBinarySensor(KeystoneCameraEntity, BinarySensorEntity):
    """A per-camera binary sensor."""

    entity_description: KeystoneCameraBinarySensorDescription

    def __init__(self, coordinator, mac: str, description) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, mac, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return the state."""
        cam = self.camera
        return None if cam is None else self.entity_description.value_fn(cam)
