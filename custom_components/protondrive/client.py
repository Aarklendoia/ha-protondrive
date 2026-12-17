"""HTTP client for protondrive-bridge."""

from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator
from typing import Any

import aiohttp

CHUNK_SIZE = 1024 * 1024
# Proton Drive transfers of a large backup can take a long time.
TRANSFER_TIMEOUT = aiohttp.ClientTimeout(total=None, sock_read=3600)


class BridgeError(Exception):
    """Error returned by the bridge or while talking to it."""


class BridgeConnectionError(BridgeError):
    """The bridge cannot be reached."""


class BridgeAuthError(BridgeError):
    """The bridge rejected the token."""


class BridgeNotFound(BridgeError):
    """Backup not found."""


async def _check(resp: aiohttp.ClientResponse) -> None:
    if resp.status < 400:
        return
    text = await resp.text()
    resp.release()
    if resp.status == 401:
        raise BridgeAuthError(text or "unauthorized")
    if resp.status == 404:
        raise BridgeNotFound(text or "not found")
    raise BridgeError(f"{resp.status}: {text}")


class BridgeClient:
    """Access to the protondrive-bridge routes."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> aiohttp.ClientResponse:
        """Send a request and check its status; the caller releases the response."""
        try:
            resp = await self._session.request(
                method,
                f"{self._url}{path}",
                headers={**self._headers, **(headers or {})},
                **kwargs,
            )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise BridgeConnectionError(str(err) or type(err).__name__) from err
        await _check(resp)
        return resp

    async def _json(self, path: str) -> Any:
        resp = await self._request("GET", path)
        try:
            return await resp.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise BridgeError(f"invalid answer: {err}") from err
        finally:
            resp.release()

    async def health(self) -> None:
        """Check that the bridge answers and accepts the token.

        Proton Drive itself is not reached, so that an outage on its side does
        not keep the integration from loading: it shows when backups are
        listed or transferred.
        """
        (await self._request("GET", "/health")).release()
        try:
            (await self._request("GET", "/auth")).release()
        except BridgeNotFound:
            # Bridge older than the /auth route.
            (await self._request("GET", "/backups")).release()

    async def list(self) -> list[dict[str, Any]]:
        return await self._json("/backups")

    async def meta(self, backup_id: str) -> dict[str, Any]:
        return await self._json(f"/backups/{backup_id}/meta")

    async def upload(
        self, backup_id: str, metadata: dict[str, Any], stream: AsyncIterator[bytes]
    ) -> None:
        meta = base64.b64encode(json.dumps(metadata).encode()).decode()
        resp = await self._request(
            "PUT",
            f"/backups/{backup_id}",
            headers={"X-Backup-Metadata": meta},
            data=stream,
            timeout=TRANSFER_TIMEOUT,
        )
        resp.release()

    async def download(self, backup_id: str) -> AsyncIterator[bytes]:
        """Open the download; raises BridgeNotFound before the first byte."""
        resp = await self._request(
            "GET", f"/backups/{backup_id}", timeout=TRANSFER_TIMEOUT
        )

        async def _iter() -> AsyncIterator[bytes]:
            try:
                async for chunk in resp.content.iter_chunked(CHUNK_SIZE):
                    yield chunk
            finally:
                resp.release()

        return _iter()

    async def delete(self, backup_id: str) -> None:
        (await self._request("DELETE", f"/backups/{backup_id}")).release()
