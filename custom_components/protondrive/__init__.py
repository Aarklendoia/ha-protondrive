"""Intégration Proton Drive : agent de sauvegarde Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import BridgeClient, BridgeError
from .const import CONF_TOKEN, CONF_URL, DATA_BACKUP_AGENT_LISTENERS

type ProtonDriveConfigEntry = ConfigEntry[BridgeClient]


async def async_setup_entry(hass: HomeAssistant, entry: ProtonDriveConfigEntry) -> bool:
    client = BridgeClient(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN]
    )
    try:
        await client.health()
    except (BridgeError, OSError) as err:
        raise ConfigEntryNotReady(f"protondrive-bridge injoignable : {err}") from err

    entry.runtime_data = client
    _notify_backup_listeners(hass)
    entry.async_on_unload(lambda: _notify_backup_listeners(hass))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ProtonDriveConfigEntry) -> bool:
    return True


@callback
def _notify_backup_listeners(hass: HomeAssistant) -> None:
    for listener in hass.data.get(DATA_BACKUP_AGENT_LISTENERS, []):
        listener()
