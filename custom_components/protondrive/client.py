"""Client HTTP pour protondrive-bridge."""

from __future__ import annotations

import base64
import json
from collections.abc import AsyncIterator
from typing import Any

import aiohttp

CHUNK_SIZE = 1024 * 1024


class BridgeError(Exception):
    """Erreur renvoyée par le service."""


class BridgeNotFound(BridgeError):
    """Sauvegarde introuvable."""


class BridgeClient:
    """Accès aux routes de protondrive-bridge."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {token}"}

    async def _check(self, resp: aiohttp.ClientResponse) -> None:
        if resp.status == 404:
            resp.release()
            raise BridgeNotFound
        if resp.status >= 400:
            text = await resp.text()
            raise BridgeError(f"{resp.status} : {text}")

    async def health(self) -> None:
        """Vérifie que le service répond et que le jeton est accepté."""
        async with self._session.get(f"{self._url}/health") as resp:
            await self._check(resp)
        async with self._session.get(f"{self._url}/backups", headers=self._headers) as resp:
            await self._check(resp)

    async def list(self) -> list[dict[str, Any]]:
        async with self._session.get(f"{self._url}/backups", headers=self._headers) as resp:
            await self._check(resp)
            return await resp.json()

    async def meta(self, backup_id: str) -> dict[str, Any]:
        async with self._session.get(
            f"{self._url}/backups/{backup_id}/meta", headers=self._headers
        ) as resp:
            await self._check(resp)
            return await resp.json()

    async def upload(
        self, backup_id: str, metadata: dict[str, Any], stream: AsyncIterator[bytes]
    ) -> None:
        meta = base64.b64encode(json.dumps(metadata).encode()).decode()
        headers = {**self._headers, "X-Backup-Metadata": meta}
        async with self._session.put(
            f"{self._url}/backups/{backup_id}",
            headers=headers,
            data=stream,
            timeout=aiohttp.ClientTimeout(total=None, sock_read=3600),
        ) as resp:
            await self._check(resp)

    async def download(self, backup_id: str) -> AsyncIterator[bytes]:
        """Ouvre le téléchargement ; lève BridgeNotFound avant le premier octet."""
        resp = await self._session.get(
            f"{self._url}/backups/{backup_id}",
            headers=self._headers,
            timeout=aiohttp.ClientTimeout(total=None, sock_read=3600),
        )
        try:
            await self._check(resp)
        except BaseException:
            resp.release()
            raise

        async def _iter() -> AsyncIterator[bytes]:
            try:
                async for chunk in resp.content.iter_chunked(CHUNK_SIZE):
                    yield chunk
            finally:
                resp.release()

        return _iter()

    async def delete(self, backup_id: str) -> None:
        async with self._session.delete(
            f"{self._url}/backups/{backup_id}", headers=self._headers
        ) as resp:
            await self._check(resp)
