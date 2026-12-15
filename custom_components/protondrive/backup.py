"""Proton Drive backup agent."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

from homeassistant.components.backup import (
    AgentBackup,
    BackupAgent,
    BackupAgentError,
    BackupNotFound,
)
from homeassistant.core import HomeAssistant, callback

from . import ProtonDriveConfigEntry
from .client import BridgeError, BridgeNotFound
from .const import DATA_BACKUP_AGENT_LISTENERS, DOMAIN


async def async_get_backup_agents(hass: HomeAssistant) -> list[BackupAgent]:
    entries: list[ProtonDriveConfigEntry] = hass.config_entries.async_loaded_entries(
        DOMAIN
    )
    return [ProtonDriveBackupAgent(hass, entry) for entry in entries]


@callback
def async_register_backup_agents_listener(
    hass: HomeAssistant, *, listener: Callable[[], None], **kwargs: Any
) -> Callable[[], None]:
    hass.data.setdefault(DATA_BACKUP_AGENT_LISTENERS, []).append(listener)

    @callback
    def remove_listener() -> None:
        hass.data[DATA_BACKUP_AGENT_LISTENERS].remove(listener)
        if not hass.data[DATA_BACKUP_AGENT_LISTENERS]:
            del hass.data[DATA_BACKUP_AGENT_LISTENERS]

    return remove_listener


class ProtonDriveBackupAgent(BackupAgent):
    """Stores backups on Proton Drive through protondrive-bridge."""

    domain = DOMAIN

    def __init__(self, hass: HomeAssistant, entry: ProtonDriveConfigEntry) -> None:
        super().__init__()
        self._client = entry.runtime_data
        self.name = entry.title
        self.unique_id = entry.entry_id

    async def async_upload_backup(
        self,
        *,
        open_stream: Callable[[], Coroutine[Any, Any, AsyncIterator[bytes]]],
        backup: AgentBackup,
        **kwargs: Any,
    ) -> None:
        try:
            await self._client.upload(
                backup.backup_id, backup.as_dict(), await open_stream()
            )
        except BridgeError as err:
            raise BackupAgentError(f"Upload to Proton Drive failed: {err}") from err

    async def async_download_backup(
        self, backup_id: str, **kwargs: Any
    ) -> AsyncIterator[bytes]:
        try:
            return await self._client.download(backup_id)
        except BridgeNotFound as err:
            raise BackupNotFound from err
        except BridgeError as err:
            raise BackupAgentError(f"Download from Proton Drive failed: {err}") from err

    async def async_list_backups(self, **kwargs: Any) -> list[AgentBackup]:
        try:
            return [AgentBackup.from_dict(item) for item in await self._client.list()]
        except BridgeError as err:
            raise BackupAgentError(f"Cannot list the backups: {err}") from err

    async def async_get_backup(self, backup_id: str, **kwargs: Any) -> AgentBackup:
        try:
            return AgentBackup.from_dict(await self._client.meta(backup_id))
        except BridgeNotFound as err:
            raise BackupNotFound from err
        except BridgeError as err:
            raise BackupAgentError(str(err)) from err

    async def async_delete_backup(self, backup_id: str, **kwargs: Any) -> None:
        try:
            await self._client.delete(backup_id)
        except BridgeNotFound as err:
            raise BackupNotFound from err
        except BridgeError as err:
            raise BackupAgentError(f"Delete on Proton Drive failed: {err}") from err
