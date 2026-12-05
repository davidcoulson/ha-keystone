"""Config flow for Keystone."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import KeystoneClient, KeystoneConnectionError, KeystoneForbiddenError
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .coordinator import KeystoneConfigEntry, normalize_mac


def _clean_url(value: str) -> str | None:
    """Return the dashboard base URL without a trailing slash, or None if unusable."""
    parts = urlsplit(value.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.query or parts.fragment:
        return None
    return f"{parts.scheme}://{parts.netloc}{parts.path.rstrip('/')}"


class KeystoneConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Keystone."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: KeystoneConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return KeystoneOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the dashboard URL."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = _clean_url(user_input[CONF_URL])
            if url is None:
                errors[CONF_URL] = "invalid_url"
            else:
                client = KeystoneClient(
                    async_get_clientsession(self.hass, verify_ssl=user_input[CONF_VERIFY_SSL]),
                    url,
                )
                try:
                    status = await client.status()
                except KeystoneForbiddenError:
                    errors["base"] = "forbidden"
                except KeystoneConnectionError:
                    errors["base"] = "cannot_connect"
                else:
                    mac = normalize_mac(status.get("mac"))
                    if status.get("app") != "Keystone" or mac is None:
                        errors["base"] = "not_keystone"
                    else:
                        await self.async_set_unique_id(mac)
                        self._abort_if_unique_id_configured(updates={CONF_URL: url})
                        return self.async_create_entry(
                            title="Keystone AI Port", data={**user_input, CONF_URL: url}
                        )

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_URL, default=defaults.get(CONF_URL, "")): str,
                vol.Required(
                    CONF_VERIFY_SSL, default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
                ): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class KeystoneOptionsFlow(OptionsFlow):
    """Handle Keystone options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                    int, vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
                )
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
