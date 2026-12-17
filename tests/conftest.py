"""Fixtures: a fake protondrive-bridge served by aiohttp."""

from __future__ import annotations

import base64
import json
from typing import Any

import pytest
from aiohttp import web

from custom_components.protondrive.client import BridgeClient

pytest_plugins = ["pytest_homeassistant_custom_component"]

TOKEN = "t" * 64


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


class FakeBridge:
    """In-memory bridge with the same routes and status codes as the real one."""

    def __init__(self) -> None:
        self.archives: dict[str, bytes] = {}
        self.metas: dict[str, dict[str, Any]] = {}
        self.fail: int | None = None  # status forced on the routes calling Proton
        self.has_auth = True  # False: a bridge older than the /auth route

        self.app = web.Application(
            middlewares=[self._auth], client_max_size=64 * 1024 * 1024
        )
        self.app.router.add_get("/health", self._health)
        self.app.router.add_get("/auth", self._auth_check)
        self.app.router.add_get("/backups", self._list)
        self.app.router.add_get("/backups/{id}/meta", self._meta)
        self.app.router.add_get("/backups/{id}", self._download)
        self.app.router.add_put("/backups/{id}", self._upload)
        self.app.router.add_delete("/backups/{id}", self._delete)

    @web.middleware
    async def _auth(self, request: web.Request, handler):
        if request.path == "/health":
            return await handler(request)
        if request.headers.get("Authorization") != f"Bearer {TOKEN}":
            return web.Response(status=401)
        if request.path == "/auth":
            return await handler(request)
        if self.fail:
            return web.Response(status=self.fail, text="CLI failure")
        return await handler(request)

    async def _health(self, request: web.Request) -> web.Response:
        return web.Response(text="ok")

    async def _auth_check(self, request: web.Request) -> web.Response:
        return web.Response(status=204 if self.has_auth else 404)

    async def _list(self, request: web.Request) -> web.Response:
        return web.json_response(list(self.metas.values()))

    async def _meta(self, request: web.Request) -> web.Response:
        meta = self.metas.get(request.match_info["id"])
        return web.json_response(meta) if meta else web.Response(status=404)

    async def _download(self, request: web.Request) -> web.Response:
        data = self.archives.get(request.match_info["id"])
        return web.Response(body=data) if data is not None else web.Response(status=404)

    async def _upload(self, request: web.Request) -> web.Response:
        backup_id = request.match_info["id"]
        meta = request.headers.get("X-Backup-Metadata")
        if meta is None:
            return web.Response(status=400)
        self.archives[backup_id] = await request.read()
        self.metas[backup_id] = json.loads(base64.b64decode(meta))
        return web.Response(status=201)

    async def _delete(self, request: web.Request) -> web.Response:
        backup_id = request.match_info["id"]
        if backup_id not in self.metas:
            return web.Response(status=404)
        del self.metas[backup_id]
        self.archives.pop(backup_id, None)
        return web.Response(status=204)


@pytest.fixture
def bridge() -> FakeBridge:
    return FakeBridge()


@pytest.fixture
async def bridge_client(bridge: FakeBridge, aiohttp_client, socket_enabled):
    """aiohttp test client serving the fake bridge on localhost."""
    return await aiohttp_client(bridge.app)


@pytest.fixture
def client(bridge_client) -> BridgeClient:
    return BridgeClient(bridge_client.session, str(bridge_client.make_url("")), TOKEN)
