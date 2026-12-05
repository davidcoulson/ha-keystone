"""Data update coordinator for Keystone."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .client import KeystoneClient, KeystoneError
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type KeystoneConfigEntry = ConfigEntry[KeystoneCoordinator]

MAX_STATE_LENGTH = 255  # Home Assistant rejects longer states


@dataclass(slots=True)
class KeystoneCamera:
    """One camera paired with the virtual AI Port. Fields are None when unknown."""

    mac: str
    name: str | None = None
    relay_running: bool | None = None
    hw_decode: bool | None = None
    frames_analyzed: int | None = None
    smart_events: int | None = None
    audio_events: int | None = None


@dataclass(slots=True)
class KeystoneData:
    """Snapshot of Keystone's AI Port. Everything but reachable is None when unknown."""

    reachable: bool = False
    version: str | None = None
    connected: bool | None = None
    last_error: str | None = None
    smart_events: int | None = None
    audio_events: int | None = None
    cameras: dict[str, KeystoneCamera] = field(default_factory=dict)

    @property
    def cameras_paired(self) -> int | None:
        """Number of paired cameras."""
        return len(self.cameras) if self.reachable else None

    @property
    def cameras_relaying(self) -> int | None:
        """Number of paired cameras whose relay to Protect is running."""
        if not self.reachable:
            return None
        return sum(1 for cam in self.cameras.values() if cam.relay_running)


def _count(value: Any) -> int | None:
    """Return a non-negative integer (not a bool), else None."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return int(value)


def _bool(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _text(value: Any) -> str | None:
    """Return a non-empty string cut to a valid state length, else None."""
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()[:MAX_STATE_LENGTH]


def normalize_mac(value: Any) -> str | None:
    """Return a MAC as 12 upper-case hex digits, else None."""
    if not isinstance(value, str):
        return None
    mac = value.replace(":", "").replace("-", "").upper()
    return mac if len(mac) == 12 and all(c in "0123456789ABCDEF" for c in mac) else None


def parse_status(status: dict[str, Any]) -> KeystoneData:
    """Build KeystoneData from /api/status. Malformed fields become None, never errors."""
    aiport = status.get("aiport")
    aiport = aiport if isinstance(aiport, dict) else {}
    adopted, connected = _bool(aiport.get("adopted")), _bool(aiport.get("connected"))
    cameras: dict[str, KeystoneCamera] = {}
    paired = aiport.get("pairedCameras")
    for cam in paired if isinstance(paired, list) else []:
        mac = normalize_mac(cam.get("deviceId")) if isinstance(cam, dict) else None
        if mac is None:
            continue
        cameras[mac] = KeystoneCamera(
            mac=mac,
            name=_text(cam.get("name")),
            relay_running=_bool(cam.get("relayRunning")),
            hw_decode=_bool(cam.get("vaapiActive")),
            frames_analyzed=_count(cam.get("framesAnalyzed")),
            smart_events=_count(cam.get("eventsEmitted")),
            audio_events=_count(cam.get("audioEventsEmitted")),
        )
    return KeystoneData(
        reachable=True,
        version=_text(status.get("version")),
        # Protect only talks to an adopted AI Port, so not adopted counts as not connected.
        connected=None if adopted is None or connected is None else adopted and connected,
        last_error=_text(aiport.get("lastError")),
        smart_events=_count(aiport.get("totalSmartEvents")),
        audio_events=_count(aiport.get("totalAudioEvents")),
        cameras=cameras,
    )


class KeystoneCoordinator(DataUpdateCoordinator[KeystoneData]):
    """Poll Keystone's status API."""

    config_entry: KeystoneConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: KeystoneConfigEntry, client: KeystoneClient
    ) -> None:
        """Initialise the coordinator."""
        seconds = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=min(max(seconds, MIN_SCAN_INTERVAL), MAX_SCAN_INTERVAL)
            ),
        )
        self.client = client
        self._was_reachable: bool | None = None

    async def _async_update_data(self) -> KeystoneData:
        """Fetch data. An unreachable Keystone is a state to report, not an error."""
        try:
            data = parse_status(await self.client.status())
        except KeystoneError as err:
            self._note_reachable(False, err)
            return KeystoneData()
        self._note_reachable(True)
        return data

    def _note_reachable(self, reachable: bool, err: Exception | None = None) -> None:
        """Log reachability changes once instead of every poll."""
        if reachable != self._was_reachable and (self._was_reachable is not None or not reachable):
            if reachable:
                _LOGGER.info("Keystone is reachable again")
            else:
                _LOGGER.warning("Keystone is not reachable: %s", err)
        self._was_reachable = reachable
