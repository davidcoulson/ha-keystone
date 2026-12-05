"""Parsing and coordinator tests."""

from __future__ import annotations

import logging

import pytest
from homeassistant.core import HomeAssistant

from custom_components.keystone.coordinator import KeystoneData, normalize_mac, parse_status

from .conftest import CAM_A, CAM_B, STATUS, mock_status, status


def test_parse_full() -> None:
    data = parse_status(STATUS)
    assert data.reachable and data.connected is True
    assert data.version == "0.1.8"
    assert (data.smart_events, data.audio_events, data.last_error) == (351, 16, None)
    assert data.cameras_paired == 2 and data.cameras_relaying == 1
    assert data.cameras[CAM_A].name == "Great Room"
    assert data.cameras[CAM_B].name is None
    assert data.cameras[CAM_A].hw_decode is True


def test_parse_not_adopted_is_not_connected() -> None:
    assert parse_status(status(adopted=False)).connected is False


@pytest.mark.parametrize(
    "aiport",
    [
        {"adopted": "yes"},
        {"connected": None},
        {"totalSmartEvents": True},
        {"totalSmartEvents": -1},
        {"totalSmartEvents": float("nan")},
        {"totalSmartEvents": "5"},
        {"pairedCameras": "x"},
        {"pairedCameras": [None, {"deviceId": "zz"}, {"deviceId": 5}, {}]},
    ],
)
def test_parse_malformed_fields(aiport) -> None:
    data = parse_status(status(**aiport))
    assert data.reachable


def test_parse_malformed_values() -> None:
    data = parse_status(status(adopted="yes", totalSmartEvents=-1, pairedCameras="x"))
    assert data.connected is None and data.smart_events is None and data.cameras == {}
    data = parse_status({"aiport": None, "version": "  "})
    assert data.version is None and data.cameras_paired == 0


def test_parse_last_error_truncated() -> None:
    data = parse_status(status(lastError="  " + "x" * 300))
    assert data.last_error == "x" * 255


def test_unreachable_counts_are_none() -> None:
    assert KeystoneData().cameras_paired is None
    assert KeystoneData().cameras_relaying is None


def test_normalize_mac() -> None:
    assert normalize_mac("8c:90:2d:2c:92:35") == CAM_A
    assert normalize_mac("8c-90-2d-2c-92-35") == CAM_A
    assert normalize_mac("8C902D2C92") is None
    assert normalize_mac("GGGGGGGGGGGG") is None
    assert normalize_mac(None) is None


async def test_reachability_logged_once(hass: HomeAssistant, aioclient_mock, entry, caplog) -> None:
    caplog.set_level(logging.INFO, "custom_components.keystone")
    mock_status(aioclient_mock)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    coordinator = entry.runtime_data
    assert "not reachable" not in caplog.text

    mock_status(aioclient_mock, status=502)
    await coordinator.async_refresh()
    await coordinator.async_refresh()
    assert caplog.text.count("Keystone is not reachable") == 1
    assert coordinator.data.reachable is False

    mock_status(aioclient_mock)
    await coordinator.async_refresh()
    assert caplog.text.count("Keystone is reachable again") == 1


async def test_unreachable_at_startup(hass: HomeAssistant, aioclient_mock, entry, caplog) -> None:
    mock_status(aioclient_mock, status=403)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert "Keystone is not reachable" in caplog.text
