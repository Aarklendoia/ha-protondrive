"""Setup and backup agent, through the fake bridge."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from homeassistant.components.backup import (
    AddonInfo,
    AgentBackup,
    BackupAgentError,
    BackupNotFound,
    Folder,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.protondrive import backup as backup_platform
from custom_components.protondrive.const import (
    CONF_TOKEN,
    CONF_URL,
    DATA_BACKUP_AGENT_LISTENERS,
    DOMAIN,
)

from .conftest import TOKEN

BACKUP = AgentBackup(
    addons=[AddonInfo(name="Test", slug="test", version="1.0.0")],
    backup_id="abc123",
    database_included=True,
    date="2026-12-15T10:00:00.000Z",
    extra_metadata={"with_automatic_settings": True},
    folders=[Folder.MEDIA],
    homeassistant_included=True,
    homeassistant_version="2026.12.0",
    name="Test backup",
    protected=False,
    size=11,
)


@pytest.fixture
async def entry(hass: HomeAssistant, bridge_client) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Proton Drive",
        data={CONF_URL: str(bridge_client.make_url("")), CONF_TOKEN: TOKEN},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.protondrive.async_get_clientsession",
        return_value=bridge_client.session,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
async def agent(hass: HomeAssistant, entry: MockConfigEntry):
    agents = await backup_platform.async_get_backup_agents(hass)
    assert len(agents) == 1
    return agents[0]


async def _stream():
    yield b"hello "
    yield b"world"


async def test_setup_not_ready(hass: HomeAssistant, bridge_client) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_URL: str(bridge_client.make_url("")), CONF_TOKEN: "wrong"},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.protondrive.async_get_clientsession",
        return_value=bridge_client.session,
    ):
        await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_setup_while_proton_is_down(
    hass: HomeAssistant, bridge_client, bridge
) -> None:
    bridge.fail = 502
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_URL: str(bridge_client.make_url("")), CONF_TOKEN: TOKEN},
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.protondrive.async_get_clientsession",
        return_value=bridge_client.session,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED


async def test_agent_identity(entry: MockConfigEntry, agent) -> None:
    assert agent.domain == DOMAIN
    assert agent.name == "Proton Drive"
    assert agent.unique_id == entry.entry_id
    assert agent.agent_id == f"{DOMAIN}.{entry.entry_id}"


async def test_round_trip(agent, bridge) -> None:
    async def open_stream():
        return _stream()

    await agent.async_upload_backup(open_stream=open_stream, backup=BACKUP)
    assert bridge.archives["abc123"] == b"hello world"

    assert await agent.async_list_backups() == [BACKUP]
    assert await agent.async_get_backup("abc123") == BACKUP
    stream = await agent.async_download_backup("abc123")
    assert b"".join([chunk async for chunk in stream]) == b"hello world"

    await agent.async_delete_backup("abc123")
    assert await agent.async_list_backups() == []


async def test_not_found(agent) -> None:
    with pytest.raises(BackupNotFound):
        await agent.async_get_backup("missing")
    with pytest.raises(BackupNotFound):
        await agent.async_download_backup("missing")
    with pytest.raises(BackupNotFound):
        await agent.async_delete_backup("missing")


async def test_bridge_failure(agent, bridge) -> None:
    bridge.fail = 502

    async def open_stream():
        return _stream()

    with pytest.raises(BackupAgentError, match="502"):
        await agent.async_upload_backup(open_stream=open_stream, backup=BACKUP)
    with pytest.raises(BackupAgentError):
        await agent.async_list_backups()
    with pytest.raises(BackupAgentError):
        await agent.async_download_backup("abc123")
    with pytest.raises(BackupAgentError):
        await agent.async_delete_backup("abc123")


async def test_listeners(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    calls = []

    def listener() -> None:
        calls.append(1)

    remove = backup_platform.async_register_backup_agents_listener(
        hass, listener=listener
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert calls == [1]

    remove()
    assert listener not in hass.data.get(DATA_BACKUP_AGENT_LISTENERS, [])
