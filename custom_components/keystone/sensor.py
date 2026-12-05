"""Sensors for Keystone."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import KeystoneCamera, KeystoneConfigEntry, KeystoneCoordinator, KeystoneData
from .entity import KeystoneCameraEntity, KeystoneEntity, add_camera_entities


@dataclass(frozen=True, kw_only=True)
class KeystoneSensorDescription(SensorEntityDescription):
    """Describes a Keystone AI Port sensor."""

    value_fn: Callable[[KeystoneData], int | str | None]


@dataclass(frozen=True, kw_only=True)
class KeystoneCameraSensorDescription(SensorEntityDescription):
    """Describes a per-camera sensor."""

    value_fn: Callable[[KeystoneCamera], int | None]


SENSORS: tuple[KeystoneSensorDescription, ...] = (
    KeystoneSensorDescription(
        key="cameras_paired",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.cameras_paired,
    ),
    KeystoneSensorDescription(
        key="cameras_relaying",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.cameras_relaying,
    ),
    KeystoneSensorDescription(
        key="smart_events",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.smart_events,
    ),
    KeystoneSensorDescription(
        key="audio_events",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda d: d.audio_events,
    ),
    KeystoneSensorDescription(
        key="last_error",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.last_error,
    ),
)

CAMERA_SENSORS: tuple[KeystoneCameraSensorDescription, ...] = (
    KeystoneCameraSensorDescription(
        key="smart_events",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda c: c.smart_events,
    ),
    KeystoneCameraSensorDescription(
        key="audio_events",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda c: c.audio_events,
    ),
    KeystoneCameraSensorDescription(
        key="frames_analyzed",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda c: c.frames_analyzed,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KeystoneConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(KeystoneSensor(coordinator, desc) for desc in SENSORS)

    def _camera_entities(coord: KeystoneCoordinator, mac: str):
        return [KeystoneCameraSensor(coord, mac, desc) for desc in CAMERA_SENSORS]

    add_camera_entities(entry, async_add_entities, _camera_entities)


class KeystoneSensor(KeystoneEntity, SensorEntity):
    """A Keystone AI Port sensor."""

    entity_description: KeystoneSensorDescription

    def __init__(self, coordinator, description: KeystoneSensorDescription) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> int | str | None:
        """Return the state."""
        return self.entity_description.value_fn(self.coordinator.data)


class KeystoneCameraSensor(KeystoneCameraEntity, SensorEntity):
    """A per-camera sensor."""

    entity_description: KeystoneCameraSensorDescription

    def __init__(self, coordinator, mac: str, description) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, mac, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> int | None:
        """Return the state."""
        cam = self.camera
        return None if cam is None else self.entity_description.value_fn(cam)
