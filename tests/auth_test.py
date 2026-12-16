# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Tests for bearer token checks on the HTTP app and for the startup check."""

from contextlib import asynccontextmanager

import httpx
import pytest

from kgi_mcp.auth import TokenFileVerifier, build_auth
from kgi_mcp.server import HTTP_OPTIONS, create_server

TOKEN = "s3cr3t-token_for-tests"
LIST_TOOLS = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


@asynccontextmanager
async def http_client(catalog, settings):
    mcp = create_server(catalog, settings, TokenFileVerifier({TOKEN: "alice"}))
    app = mcp.http_app(**HTTP_OPTIONS)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


@pytest.mark.asyncio
async def test_mcp_without_token(catalog, settings):
    async with http_client(catalog, settings) as client:
        response = await client.post("/mcp", json=LIST_TOOLS, headers=HEADERS)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_mcp_with_wrong_token(catalog, settings):
    async with http_client(catalog, settings) as client:
        headers = {**HEADERS, "Authorization": "Bearer wrong"}
        response = await client.post("/mcp", json=LIST_TOOLS, headers=headers)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_mcp_with_valid_token(catalog, settings):
    async with http_client(catalog, settings) as client:
        headers = {**HEADERS, "Authorization": f"Bearer {TOKEN}"}
        response = await client.post("/mcp", json=LIST_TOOLS, headers=headers)
    assert response.status_code == 200
    names = {tool["name"] for tool in response.json()["result"]["tools"]}
    assert names == {"list_knowledge_graphs", "get_knowledge_graph", "run_sparql"}


@pytest.mark.asyncio
async def test_health_without_token(catalog, settings):
    async with http_client(catalog, settings) as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["knowledge_graphs"] == 5
    assert response.json()["monitor_loaded"] is True


def auth_settings(tokens_file, mode="token"):
    return {"mode": mode, "tokens_file": tokens_file}


def test_http_refused_with_missing_token_file(tmp_path):
    with pytest.raises(SystemExit) as raised:
        build_auth("http", auth_settings(tmp_path / "tokens.toml"))
    assert "Cannot read token file" in str(raised.value)


def test_http_refused_with_empty_token_file(tmp_path):
    tokens_file = tmp_path / "tokens.toml"
    tokens_file.write_text("[tokens]\n")
    with pytest.raises(SystemExit):
        build_auth("http", auth_settings(tokens_file))


def test_http_refused_with_unknown_mode(tmp_path):
    with pytest.raises(SystemExit) as raised:
        build_auth("http", auth_settings(tmp_path / "tokens.toml", mode="off"))
    assert "auth.mode" in str(raised.value)


def test_http_with_token_file(tmp_path):
    tokens_file = tmp_path / "tokens.toml"
    tokens_file.write_text(f'[tokens]\n{TOKEN} = "alice"\n')
    assert isinstance(build_auth("http", auth_settings(tokens_file)), TokenFileVerifier)


def test_http_open_with_auth_none(tmp_path):
    assert build_auth("http", auth_settings(tmp_path / "missing.toml", mode="none")) is None


def test_stdio_needs_no_token(tmp_path):
    assert build_auth("stdio", auth_settings(tmp_path / "missing.toml")) is None
