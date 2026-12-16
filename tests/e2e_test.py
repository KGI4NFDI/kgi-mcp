# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""End-to-end test: the real server process over HTTP, queried by an MCP client."""

import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
import yaml
from fastmcp import Client

DATA_DIR = Path(__file__).parent
TOKEN = "s3cr3t-token_for-tests"
STARTUP_SECONDS = 30
SELECT_RESULT = {
    "head": {"vars": ["claim", "label"]},
    "results": {
        "bindings": [
            {
                "claim": {"type": "uri", "value": "http://data.gesis.org/claimskg/claim/1"},
                "label": {"type": "literal", "value": "Ein Satz", "xml:lang": "de"},
            }
        ]
    },
}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_health(url: str, process: subprocess.Popen, log_path):
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            pytest.fail(f"Server exited during startup:\n{log_path.read_text()}")
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.2)
    pytest.fail(f"Server did not answer within {STARTUP_SECONDS} s:\n{log_path.read_text()}")


@pytest.fixture()
def server_url(tmp_path, httpserver):
    """Start kgi-mcp over HTTP with local sources and yield its base URL."""
    httpserver.expect_request("/sparql", method="POST").respond_with_json(
        SELECT_RESULT, content_type="application/sparql-results+json"
    )
    # Point ClaimsKG to the local endpoint, so run_sparql needs no network.
    monitor = yaml.safe_load((DATA_DIR / "knowledge_graphs.yaml").read_text(encoding="utf-8"))
    monitor["kgs"]["KGR4"]["endpoint_url"] = httpserver.url_for("/sparql")
    monitor_path = tmp_path / "knowledge_graphs.yaml"
    monitor_path.write_text(yaml.safe_dump(monitor), encoding="utf-8")

    port = free_port()
    (tmp_path / "tokens.toml").write_text(f'[tokens]\n{TOKEN} = "e2e"\n')
    config = tmp_path / "config.toml"
    config.write_text(
        f'[registry]\nsparql_url = "{DATA_DIR / "registry_response.json"}"\n\n'
        f'[monitor]\nyaml_url = "{monitor_path}"\n\n'
        f'[server]\ntransport = "http"\nport = {port}\n'
    )

    log_path = tmp_path / "server.log"
    with open(log_path, "w") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "kgi_mcp", "--config", str(config)],
            cwd=tmp_path,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    base_url = f"http://127.0.0.1:{port}"
    try:
        wait_for_health(f"{base_url}/health", process, log_path)
        yield base_url
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@pytest.mark.asyncio
async def test_server_end_to_end(server_url):
    health = httpx.get(f"{server_url}/health").json()
    assert health["knowledge_graphs"] == 5
    assert health["monitor_loaded"] is True

    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    headers = {"Accept": "application/json, text/event-stream"}
    assert httpx.post(f"{server_url}/mcp", json=request, headers=headers).status_code == 401

    async with Client(f"{server_url}/mcp", auth=TOKEN) as client:
        tools = {tool.name for tool in await client.list_tools()}
        assert tools == {"list_knowledge_graphs", "get_knowledge_graph", "run_sparql"}

        graph = await client.call_tool("get_knowledge_graph", {"kg_id": "kgr4"})
        assert graph.structured_content["sparql_url"].endswith("/sparql")

        result = await client.call_tool(
            "run_sparql",
            {"kg_id": "KGR4", "query": "SELECT ?claim ?label WHERE { ?claim ?p ?label }"},
        )
    rows = result.structured_content["rows"]
    assert rows == [{"claim": "http://data.gesis.org/claimskg/claim/1", "label": "Ein Satz@de"}]
    assert result.structured_content["query"].rstrip().endswith("LIMIT 50")
