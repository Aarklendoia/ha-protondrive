"""BridgeClient against the fake bridge."""

from __future__ import annotations

import aiohttp
import pytest

from custom_components.protondrive.client import (
    CHUNK_SIZE,
    BridgeAuthError,
    BridgeClient,
    BridgeConnectionError,
    BridgeError,
    BridgeNotFound,
)

from .conftest import TOKEN


async def _stream(*parts: bytes):
    for part in parts:
        yield part


async def _read(it) -> bytes:
    return b"".join([chunk async for chunk in it])


async def test_round_trip(client: BridgeClient, bridge) -> None:
    await client.health()
    assert await client.list() == []

    archive = b"x" * (CHUNK_SIZE + 123)  # more than one chunk each way
    meta = {"backup_id": "abc123", "name": "Backup"}
    await client.upload("abc123", meta, _stream(archive[:1000], archive[1000:]))

    assert bridge.archives["abc123"] == archive
    assert await client.list() == [meta]
    assert await client.meta("abc123") == meta
    assert await _read(await client.download("abc123")) == archive

    await client.delete("abc123")
    assert await client.list() == []


async def test_not_found(client: BridgeClient) -> None:
    with pytest.raises(BridgeNotFound):
        await client.meta("missing")
    with pytest.raises(BridgeNotFound):
        await client.download("missing")
    with pytest.raises(BridgeNotFound):
        await client.delete("missing")


async def test_bad_token(bridge_client) -> None:
    client = BridgeClient(
        bridge_client.session, str(bridge_client.make_url("")), "wrong"
    )
    with pytest.raises(BridgeAuthError):
        await client.health()


async def test_bridge_failure(client: BridgeClient, bridge) -> None:
    bridge.fail = 502
    with pytest.raises(BridgeError, match="502: CLI failure") as err:
        await client.list()
    assert not isinstance(err.value, (BridgeAuthError, BridgeNotFound))


async def test_health_ignores_proton_outage(client: BridgeClient, bridge) -> None:
    bridge.fail = 502
    await client.health()


async def test_health_with_older_bridge(client: BridgeClient, bridge) -> None:
    bridge.has_auth = False
    await client.health()
    bridge.fail = 502
    with pytest.raises(BridgeError, match="502"):
        await client.health()


@pytest.mark.usefixtures("socket_enabled")
async def test_unreachable() -> None:
    async with aiohttp.ClientSession() as session:
        # Port 9 (discard) on localhost: nothing listens there.
        client = BridgeClient(session, "http://127.0.0.1:9", TOKEN)
        with pytest.raises(BridgeConnectionError):
            await client.health()
