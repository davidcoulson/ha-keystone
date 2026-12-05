"""Entity, device and diagnostics tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.keystone import async_remove_config_entry_device, async_unload_entry
from custom_components.keystone.const import DOMAIN
from custom_components.keystone.diagnostics import async_get_config_entry_diagnostics
from custom_components.keystone.entity import _registry_name

from .conftest import CAM_A, CAM_B, MAC, STATUS, mock_status, status


async def _setup(hass, aioclient_mock, entry, data=STATUS):
    mock_status(aioclient_mock, data)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data


def _eid(hass, platform, unique_id):
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)


def _state(hass, platform, unique_id):
    return hass.states.get(_eid(hass, platform, unique_id)).state


async def test_entities(hass: HomeAssistant, aioclient_mock, entry) -> None:
    await _setup(hass, aioclient_mock, entry)
    assert _state(hass, "binary_sensor", f"{MAC}_reachable") == "on"
    assert _state(hass, "binary_sensor", f"{MAC}_protect_connected") == "on"
    assert _state(hass, "sensor", f"{MAC}_cameras_paired") == "2"
    assert _state(hass, "sensor", f"{MAC}_cameras_relaying") == "1"
    assert _state(hass, "sensor", f"{MAC}_smart_events") == "351"
    assert _state(hass, "sensor", f"{MAC}_last_error") == "unknown"
    assert _state(hass, "binary_sensor", f"{CAM_A}_relay") == "on"
    assert _state(hass, "binary_sensor", f"{CAM_B}_relay") == "off"
    assert _state(hass, "sensor", f"{CAM_A}_smart_events") == "300"
    # disabled by default
    assert hass.states.get(_eid(hass, "sensor", f"{CAM_A}_frames_analyzed")) is None

    devices = dr.async_get(hass)
    hub = devices.async_get_device(identifiers={(DOMAIN, MAC)})
    assert hub.sw_version == "0.1.8" and hub.configuration_url == entry.data["url"]
    cam = devices.async_get_device(identifiers={(DOMAIN, CAM_A)})
    assert cam.name == "Great Room" and cam.via_device_id == hub.id
    assert (
        devices.async_get_device(identifiers={(DOMAIN, CAM_B)}).name == "Camera 8c:90:2d:2c:92:36"
    )


async def test_disabled_entity_values(hass: HomeAssistant, aioclient_mock, entry) -> None:
    coordinator = await _setup(hass, aioclient_mock, entry)
    registry = er.async_get(hass)
    for platform, uid in (
        ("sensor", f"{CAM_A}_frames_analyzed"),
        ("binary_sensor", f"{CAM_A}_hw_decode"),
    ):
        registry.async_update_entity(_eid(hass, platform, uid), disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert coordinator is not entry.runtime_data
    assert _state(hass, "sensor", f"{CAM_A}_frames_analyzed") == "6000"
    assert _state(hass, "binary_sensor", f"{CAM_A}_hw_decode") == "on"


async def test_unreachable(hass: HomeAssistant, aioclient_mock, entry) -> None:
    coordinator = await _setup(hass, aioclient_mock, entry)
    mock_status(aioclient_mock, status=502)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "binary_sensor", f"{MAC}_reachable") == "off"
    assert _state(hass, "binary_sensor", f"{MAC}_protect_connected") == "unavailable"
    assert _state(hass, "sensor", f"{CAM_A}_smart_events") == "unavailable"


async def test_camera_added_and_removed(hass: HomeAssistant, aioclient_mock, entry) -> None:
    one_cam = status(pairedCameras=STATUS["aiport"]["pairedCameras"][:1])
    coordinator = await _setup(hass, aioclient_mock, entry, one_cam)
    assert _eid(hass, "sensor", f"{CAM_B}_smart_events") is None

    mock_status(aioclient_mock)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "sensor", f"{CAM_B}_smart_events") == "51"

    mock_status(aioclient_mock, one_cam)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert _state(hass, "sensor", f"{CAM_B}_smart_events") == "unavailable"
    assert _state(hass, "binary_sensor", f"{CAM_B}_relay") == "unavailable"

    devices = dr.async_get(hass)
    get = devices.async_get_device
    assert await async_remove_config_entry_device(hass, entry, get(identifiers={(DOMAIN, CAM_B)}))
    assert not await async_remove_config_entry_device(
        hass, entry, get(identifiers={(DOMAIN, CAM_A)})
    )
    assert not await async_remove_config_entry_device(hass, entry, get(identifiers={(DOMAIN, MAC)}))


async def test_remove_device_when_not_loaded(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={"url": "x"})
    device = dr.DeviceEntry(identifiers={(DOMAIN, CAM_A)})
    assert await async_remove_config_entry_device(hass, entry, device)


async def test_diagnostics_and_unload(hass: HomeAssistant, aioclient_mock, entry) -> None:
    await _setup(hass, aioclient_mock, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["data"]["cameras"][CAM_A]["smart_events"] == 300
    assert await hass.config_entries.async_unload(entry.entry_id)
    # reload_code stays registered so new code can still be loaded
    assert hass.services.has_service(DOMAIN, "reload_code")


async def test_unload_failure(hass: HomeAssistant, aioclient_mock, entry) -> None:
    await _setup(hass, aioclient_mock, entry)
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_unload_platforms", return_value=False
    ):
        assert not await async_unload_entry(hass, entry)


async def test_diagnostics_not_loaded(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert (await async_get_config_entry_diagnostics(hass, entry))["data"] is None


async def test_reload_code(hass: HomeAssistant, aioclient_mock, entry) -> None:
    old = await _setup(hass, aioclient_mock, entry)
    await hass.services.async_call(DOMAIN, "reload_code", blocking=True)
    await hass.async_block_till_done()
    assert entry.runtime_data is not old
    assert type(entry.runtime_data) is not type(old)  # new class from freshly imported code
    assert _state(hass, "sensor", f"{MAC}_cameras_paired") == "2"


async def test_camera_named_from_other_device(hass: HomeAssistant, aioclient_mock, entry) -> None:
    other = MockConfigEntry(domain="unifiprotect")
    other.add_to_hass(hass)
    devices = dr.async_get(hass)
    devices.async_get_or_create(
        config_entry_id=other.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "8c:90:2d:2c:92:36")},
        name="Sun Room",
    )
    await _setup(hass, aioclient_mock, entry)
    assert devices.async_get_device(identifiers={(DOMAIN, CAM_B)}).name == "Sun Room"
    # Keystone's own name wins when it has one
    assert devices.async_get_device(identifiers={(DOMAIN, CAM_A)}).name == "Great Room"


async def test_registry_name_prefers_protect(hass: HomeAssistant) -> None:
    protect, onvif = MockConfigEntry(domain="unifiprotect"), MockConfigEntry(domain="onvif")
    protect.add_to_hass(hass)
    onvif.add_to_hass(hass)
    conn = {(dr.CONNECTION_NETWORK_MAC, "8c:90:2d:2c:92:36")}

    def dev(entry_id, name, name_by_user=None):
        return dr.DeviceEntry(
            config_entries={entry_id}, connections=conn, name=name, name_by_user=name_by_user
        )

    cases = [
        ([dev(onvif.entry_id, "C121"), dev(protect.entry_id, "Sun Room")], "Sun Room"),
        ([dev(protect.entry_id, None), dev("gone", "C121", "Sunny")], "Sunny"),
        ([dev(onvif.entry_id, None)], None),
        ([], None),
    ]
    for found, expected in cases:
        registry = MagicMock(devices={d.id: d for d in found})
        with patch("custom_components.keystone.entity.dr.async_get", return_value=registry):
            assert _registry_name(hass, CAM_B) == expected
