# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""The MCP server: tools for choosing and querying knowledge graphs, and /health."""

import logging
from typing import Annotated

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import TokenVerifier
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse

from kgi_mcp import __version__
from kgi_mcp.catalog import Catalog, KnowledgeGraph, KnowledgeGraphSummary, summarize
from kgi_mcp.sparql import QueryError, SparqlError, prepare_query, run_query

logger = logging.getLogger(__name__)

INSTRUCTIONS = """\
This server gives access to the research knowledge graphs of the KGI4NFDI registry \
(German National Research Data Infrastructure). Work in this order:

1. Call list_knowledge_graphs and choose the graph or graphs that fit the question. \
Say which ones you chose and why. If none fits, say so instead of guessing.
2. Call get_knowledge_graph for each chosen graph to get its SPARQL URL, ontologies \
and other details.
3. This server provides no schema information. Before writing the real query, explore \
the graph with small queries through run_sparql: the most used classes \
(SELECT ?class (COUNT(?s) AS ?n) WHERE { ?s a ?class } GROUP BY ?class \
ORDER BY DESC(?n) LIMIT 20), the properties of a relevant class, and a few sample instances.
4. Then write the query for the question, using only classes and properties you have \
seen, and run it with run_sparql.

Queries can only be sent through run_sparql, never to an endpoint directly, and must be \
read-only (SELECT, ASK, CONSTRUCT, DESCRIBE).
"""

# Stateless JSON responses, so the server runs behind a proxy without sticky sessions.
HTTP_OPTIONS = {"path": "/mcp", "stateless_http": True, "json_response": True}

KgId = Annotated[
    str,
    Field(description="Registry ID of the knowledge graph, e.g. KGR7 (case-insensitive)."),
]


def create_server(catalog: Catalog, settings: dict, auth: TokenVerifier | None = None) -> FastMCP:
    """Build the MCP server for a loaded catalog.

    Args:
        catalog: The merged knowledge graphs.
        settings: Resolved settings, as returned by config.get_settings().
        auth: Token verifier for HTTP, None for no access check.

    Returns:
        The server, ready to run.
    """
    mcp = FastMCP("kgi-mcp", instructions=INSTRUCTIONS, version=__version__, auth=auth)
    by_lower_id = {kg_id.lower(): record for kg_id, record in catalog.graphs.items()}
    sparql_settings = settings["sparql"]

    def find(kg_id: str) -> KnowledgeGraph:
        record = by_lower_id.get(kg_id.strip().lower())
        if record is None:
            raise ToolError(
                f"Unknown knowledge graph ID '{kg_id}'. Valid IDs: {', '.join(catalog.graphs)}"
            )
        return record

    @mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
    def list_knowledge_graphs() -> list[KnowledgeGraphSummary]:
        """List all knowledge graphs of the KGI4NFDI registry.

        Returns id, title, description, NFDI consortium, website and whether a SPARQL
        endpoint is known. Use it to choose the graph that fits a question.
        """
        return [summarize(graph) for graph in catalog.graphs.values()]

    @mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": False})
    def get_knowledge_graph(kg_id: KgId) -> KnowledgeGraph:
        """Return all known details of one knowledge graph, including its SPARQL URL."""
        return find(kg_id)

    @mcp.tool(annotations={"readOnlyHint": True, "openWorldHint": True}, output_schema=None)
    async def run_sparql(
        kg_id: KgId,
        query: Annotated[
            str,
            Field(
                description="Read-only SPARQL query (SELECT, ASK, CONSTRUCT or DESCRIBE). "
                "Updates are rejected."
            ),
        ],
        max_rows: Annotated[
            int,
            Field(
                description="LIMIT appended to a SELECT, CONSTRUCT or DESCRIBE without one, "
                "and the most SELECT rows returned even if the query's own LIMIT is higher. "
                f"Clamped to 1-{sparql_settings['max_rows']}."
            ),
        ] = 50,
    ) -> dict | str:
        """Run a read-only SPARQL query against the endpoint of one knowledge graph.

        SELECT returns variables and rows (with truncated: true if rows were cut at
        max_rows), ASK returns a boolean, CONSTRUCT and DESCRIBE return Turtle text.
        An HTTP error from the endpoint is returned as {"error": ...} so the query can be
        fixed.
        """
        record = find(kg_id)
        url = record["sparql_url"]
        if url is None:
            raise ToolError(f"{record['id']} ({record['title']}) has no known SPARQL endpoint.")
        rows = min(max(max_rows, 1), sparql_settings["max_rows"])
        try:
            prepared = prepare_query(query, rows)
        except QueryError as error:
            raise ToolError(str(error))
        timeout = sparql_settings["timeout"]
        try:
            return await run_query(url, prepared, timeout, sparql_settings["max_bytes"])
        except httpx.TimeoutException:
            raise ToolError(f"The endpoint {url} did not answer within {timeout} seconds.")
        except httpx.HTTPError as error:
            raise ToolError(f"Cannot reach the endpoint {url}: {error}")
        except SparqlError as error:
            raise ToolError(str(error))

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "knowledge_graphs": len(catalog.graphs),
                "loaded_at": catalog.loaded_at,
                "monitor_loaded": catalog.monitor_loaded,
            }
        )

    return mcp
