"""Minimal read-only client for Keystone's status API."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import REQUEST_TIMEOUT, STATUS_PATH


class KeystoneError(Exception):
    """Base error for Keystone API problems."""


class KeystoneConnectionError(KeystoneError):
    """Keystone could not be reached or answered badly."""


class KeystoneForbiddenError(KeystoneError):
    """Keystone's web.allowed_clients rejected Home Assistant's address."""


class KeystoneClient:
    """GET-only client; the dashboard API has no authentication."""

    def __init__(self, session: aiohttp.ClientSession, base_url: str) -> None:
        """Initialise the client."""
        self._session = session
        self._base_url = base_url.rstrip("/")

    async def status(self) -> dict[str, Any]:
        """Fetch /api/status."""
        try:
            async with (
                asyncio.timeout(REQUEST_TIMEOUT),
                self._session.get(f"{self._base_url}{STATUS_PATH}") as resp,
            ):
                if resp.status == 403:
                    raise KeystoneForbiddenError(f"{STATUS_PATH} returned 403")
                if resp.status >= 400:
                    raise KeystoneConnectionError(f"{STATUS_PATH} returned {resp.status}")
                data = await resp.json(content_type=None)
        except KeystoneError:
            raise
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise KeystoneConnectionError(str(err)) from err
        if not isinstance(data, dict):
            raise KeystoneConnectionError("status is not a JSON object")
        return data
