"""Config flow for the Proton Drive integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import BridgeAuthError, BridgeClient, BridgeError
from .const import CONF_TOKEN, CONF_URL, DOMAIN

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL, default="http://127.0.0.1:8787"): str,
        vol.Required(CONF_TOKEN): str,
    }
)


class ProtonDriveConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_URL: user_input[CONF_URL]})
            client = BridgeClient(
                async_get_clientsession(self.hass),
                user_input[CONF_URL],
                user_input[CONF_TOKEN],
            )
            try:
                await client.health()
            except BridgeAuthError:
                errors["base"] = "invalid_auth"
            except BridgeError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Proton Drive", data=user_input)

        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)
