"""Config and options flow tests."""

from __future__ import annotations

from unittest.mock import patch

import aiohttp
import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.keystone.const import DOMAIN

from .conftest import MAC, STATUS, URL, mock_status

USER_INPUT = {"url": f" {URL}/ ", "verify_ssl": True}


async def _submit(hass, user_input=USER_INPUT):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    with patch("custom_components.keystone.async_setup_entry", return_value=True):
        return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_user_success(hass: HomeAssistant, aioclient_mock) -> None:
    mock_status(aioclient_mock)
    result = await _submit(hass)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"url": URL, "verify_ssl": True}
    assert result["result"].unique_id == MAC


@pytest.mark.parametrize(
    "url", ["ftp://keystone.example", "https://", "https://k.example/?a=1", "https://k#x"]
)
async def test_invalid_url(hass: HomeAssistant, url) -> None:
    result = await _submit(hass, {"url": url, "verify_ssl": True})
    assert result["errors"] == {"url": "invalid_url"}


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"status": 403}, "forbidden"),
        ({"status": 500}, "cannot_connect"),
        ({"exc": aiohttp.ClientError}, "cannot_connect"),
        ({"exc": TimeoutError}, "cannot_connect"),
        ({"text": "not json"}, "cannot_connect"),
        ({"json": [1, 2]}, "cannot_connect"),
        ({"json": {"app": "Other", "mac": MAC}}, "not_keystone"),
        ({"json": {"app": "Keystone", "mac": "nope"}}, "not_keystone"),
    ],
)
async def test_errors(hass: HomeAssistant, aioclient_mock, kwargs, error) -> None:
    mock_status(aioclient_mock, **kwargs)
    result = await _submit(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_already_configured_updates_url(hass: HomeAssistant, aioclient_mock, entry) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, data={**entry.data, "url": "http://old"})
    mock_status(aioclient_mock)
    result = await _submit(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["url"] == URL


async def test_options(hass: HomeAssistant, aioclient_mock, entry) -> None:
    mock_status(aioclient_mock, STATUS)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 30}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {"scan_interval": 30}
    assert entry.runtime_data.update_interval.total_seconds() == 30
