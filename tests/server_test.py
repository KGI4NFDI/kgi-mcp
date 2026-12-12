# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Smoke tests for the MCP tools through an in-memory client."""

import json

import pytest
from fastmcp import Client

from kgi_mcp.server import create_server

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


@pytest.fixture()
def server(catalog, settings, httpserver):
    httpserver.expect_request("/claimskg/sparql", method="POST").respond_with_json(
        SELECT_RESULT, content_type="application/sparql-results+json"
    )
    catalog.graphs["KGR4"]["sparql_url"] = httpserver.url_for("/claimskg/sparql")
    return create_server(catalog, settings)


@pytest.mark.asyncio
async def test_list_knowledge_graphs(server):
    async with Client(server) as client:
        result = await client.call_tool("list_knowledge_graphs", {})
    graphs = {graph["id"]: graph for graph in result.structured_content["result"]}
    assert len(graphs) == 5
    assert graphs["KGR9"]["has_sparql_endpoint"] is True
    assert graphs["KGR11"]["has_sparql_endpoint"] is False
    assert graphs["KGR4"]["description"] == "a registry of claims"


@pytest.mark.asyncio
async def test_get_knowledge_graph(server):
    async with Client(server) as client:
        result = await client.call_tool("get_knowledge_graph", {"kg_id": "kgr9"})
    assert result.structured_content["id"] == "KGR9"
    assert result.structured_content["sparql_url"] == "https://www.govdata.de/sparql"


@pytest.mark.asyncio
async def test_get_unknown_knowledge_graph(server):
    async with Client(server) as client:
        result = await client.call_tool(
            "get_knowledge_graph", {"kg_id": "KGR999"}, raise_on_error=False
        )
    assert result.is_error
    assert "KGR1, KGR4, KGR9, KGR11, KGR85" in result.content[0].text


@pytest.mark.asyncio
async def test_run_sparql_select(server, httpserver):
    query = (
        "SELECT ?claim ?label WHERE { ?claim <http://www.w3.org/2000/01/rdf-schema#label> ?label }"
    )
    async with Client(server) as client:
        result = await client.call_tool("run_sparql", {"kg_id": "KGR4", "query": query})
    data = json.loads(result.content[0].text)
    assert data["variables"] == ["claim", "label"]
    assert data["rows"] == [
        {"claim": "http://data.gesis.org/claimskg/claim/1", "label": "Ein Satz@de"}
    ]
    assert data["row_count"] == 1
    assert data["query"] == f"{query}\nLIMIT 50"
    request, _ = httpserver.log[-1]
    assert request.form["query"] == data["query"]
    assert "update" not in request.form
