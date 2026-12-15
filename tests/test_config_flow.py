"""Config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.protondrive.client import (
    BridgeAuthError,
    BridgeConnectionError,
    BridgeError,
)
from custom_components.protondrive.const import CONF_TOKEN, CONF_URL, DOMAIN

INPUT = {CONF_URL: "http://127.0.0.1:8787", CONF_TOKEN: "secret"}
HEALTH = "custom_components.protondrive.client.BridgeClient.health"


async def _start(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return result


async def test_create_entry(hass: HomeAssistant) -> None:
    result = await _start(hass)
    # Also covers the setup of the new entry.
    with patch(HEALTH, AsyncMock()):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], INPUT
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Proton Drive"
    assert result["data"] == INPUT
    assert result["result"].state is ConfigEntryState.LOADED


@pytest.mark.parametrize(
    ("error", "key"),
    [
        (BridgeAuthError("401"), "invalid_auth"),
        (BridgeConnectionError("refused"), "cannot_connect"),
        (BridgeError("502"), "cannot_connect"),
    ],
)
async def test_errors(hass: HomeAssistant, error: Exception, key: str) -> None:
    result = await _start(hass)
    with patch(HEALTH, AsyncMock(side_effect=error)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], INPUT
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": key}


async def test_already_configured(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, data=INPUT).add_to_hass(hass)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
