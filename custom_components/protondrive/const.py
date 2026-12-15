"""Constants of the Proton Drive integration."""

from __future__ import annotations

from collections.abc import Callable

from homeassistant.util.hass_dict import HassKey

DOMAIN = "protondrive"

CONF_URL = "url"
CONF_TOKEN = "token"

DATA_BACKUP_AGENT_LISTENERS: HassKey[list[Callable[[], None]]] = HassKey(
    f"{DOMAIN}.backup_agent_listeners"
)
