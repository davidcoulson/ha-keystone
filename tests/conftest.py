"""Shared fixtures."""

from __future__ import annotations

import copy

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.keystone.const import DOMAIN

URL = "https://keystone.example"
MAC = "628C4A152024"
CAM_A = "8C902D2C9235"
CAM_B = "8C902D2C9236"

STATUS = {
    "app": "Keystone",
    "version": "0.1.8",
    "mac": MAC,
    "aiport": {
        "adopted": True,
        "connected": True,
        "lastError": None,
        "totalSmartEvents": 351,
        "totalAudioEvents": 16,
        "pairedCameras": [
            {
                "deviceId": CAM_A,
                "name": "Great Room",
                "relayRunning": True,
                "vaapiActive": True,
                "framesAnalyzed": 6000,
                "eventsEmitted": 300,
                "audioEventsEmitted": 10,
            },
            {
                "deviceId": CAM_B,
                "name": "",
                "relayRunning": False,
                "vaapiActive": False,
                "framesAnalyzed": 5000,
                "eventsEmitted": 51,
                "audioEventsEmitted": 6,
            },
        ],
    },
}


def status(**aiport) -> dict:
    """Return a copy of STATUS with aiport fields replaced."""
    data = copy.deepcopy(STATUS)
    data["aiport"].update(aiport)
    return data


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations."""


@pytest.fixture
def entry() -> MockConfigEntry:
    """Return a config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Keystone AI Port",
        unique_id=MAC,
        data={"url": URL, "verify_ssl": True},
    )


def mock_status(aioclient_mock, data=STATUS, **kwargs) -> None:
    """Serve /api/status."""
    aioclient_mock.clear_requests()
    if kwargs:
        aioclient_mock.get(f"{URL}/api/status", **kwargs)
    else:
        aioclient_mock.get(f"{URL}/api/status", json=data)
