# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Check SPARQL queries for read-only use and run them against a graph endpoint."""

import logging
import re
from dataclasses import dataclass

import httpx
from rdflib.plugins.sparql.parser import parseQuery

from kgi_mcp import USER_AGENT

logger = logging.getLogger(__name__)

SPARQL_JSON = "application/sparql-results+json"
TURTLE = "text/turtle"
ACCEPT = {
    "SELECT": SPARQL_JSON,
    "ASK": SPARQL_JSON,
    "CONSTRUCT": TURTLE,
    "DESCRIBE": TURTLE,
    None: f"{SPARQL_JSON}, {TURTLE};q=0.9, */*;q=0.1",
}
PARSED_FORMS = {
    "SelectQuery": "SELECT",
    "AskQuery": "ASK",
    "ConstructQuery": "CONSTRUCT",
    "DescribeQuery": "DESCRIBE",
}
PROLOGUE = re.compile(r"\s*(?:#[^\n]*|PREFIX\s+[^\s:]*:\s*<[^>]*>|BASE\s*<[^>]*>)", re.I)
UPDATE_LINE = re.compile(
    r"^\s*(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|ADD|MOVE|COPY|WITH)\b", re.I | re.M
)
QUERY_FORM = re.compile(r"(SELECT|ASK|CONSTRUCT|DESCRIBE)\b", re.I)


class QueryError(ValueError):
    """The query is empty or not read-only."""


class SparqlError(Exception):
    """The endpoint answered with something that is not a usable result."""


@dataclass
class PreparedQuery:
    """A checked query, ready to send.

    Attributes:
        text: The query as it will be sent.
        form: SELECT, ASK, CONSTRUCT, DESCRIBE, or None if unknown.
        max_rows: Most SELECT rows to return, whatever LIMIT the query has.
    """

    text: str
    form: str | None
    max_rows: int


def strip_prologue(query: str) -> str:
    """Return the query without leading PREFIX and BASE declarations and comments.

    Args:
        query: A SPARQL query or update.
    """
    pos = 0
    while match := PROLOGUE.match(query, pos):
        pos = match.end()
    return query[pos:].lstrip()


def prepare_query(query: str, max_rows: int) -> PreparedQuery:
    """Reject updates and add a LIMIT where one is missing.

    Args:
        query: The query from the agent.
        max_rows: LIMIT to append to a SELECT, CONSTRUCT or DESCRIBE without one, and
            the most SELECT rows to return.

    Returns:
        The query to send and its form.

    Raises:
        QueryError: If the query is empty or looks like an update.
    """
    if not query or not query.strip():
        raise QueryError("The query is empty.")
    try:
        body = parseQuery(query)[1]
    except Exception:
        # Vendor syntax (Virtuoso, QLever, ...) does not parse; pass it on unless it is an update.
        body = None
    if body is None:
        rest = strip_prologue(query)
        if UPDATE_LINE.search(rest):
            raise QueryError(
                "Only read-only queries (SELECT, ASK, CONSTRUCT, DESCRIBE) are allowed."
            )
        match = QUERY_FORM.match(rest)
        return PreparedQuery(query, match.group(1).upper() if match else None, max_rows)

    form = PARSED_FORMS.get(body.name)
    # CompValue.get returns the key itself for a missing key, so test with in.
    has_limit = "limitoffset" in body and "limit" in body["limitoffset"]
    if form != "ASK" and not has_limit:
        # On a new line, so a trailing comment cannot swallow it.
        query = f"{query.rstrip()}\nLIMIT {max_rows}"
    return PreparedQuery(query, form, max_rows)


def _term(binding: dict) -> str:
    value = binding.get("value", "")
    if binding.get("xml:lang"):
        return f"{value}@{binding['xml:lang']}"
    if binding.get("type") == "bnode":
        return f"_:{value}"
    return value


def _graph_text(text: str, max_bytes: int) -> str:
    if len(text) <= max_bytes:
        return text
    return f"{text[:max_bytes]}\n# truncated after {max_bytes} characters\n"


def parse_response(response: httpx.Response, prepared: PreparedQuery, max_bytes: int):
    """Turn a successful endpoint response into a tool result.

    Args:
        response: The endpoint's response, status below 400.
        prepared: The query that was sent.
        max_bytes: Graph results are cut after this many characters.

    Returns:
        A dict for SELECT (at most max_rows rows, truncated set if more came back) and
        ASK, Turtle text for CONSTRUCT and DESCRIBE.

    Raises:
        SparqlError: If a SELECT or ASK result is no SPARQL JSON.
    """
    if prepared.form in ("CONSTRUCT", "DESCRIBE"):
        return _graph_text(response.text, max_bytes)
    try:
        data = response.json()
    except ValueError:
        data = None
    if isinstance(data, dict) and "boolean" in data:
        return {"boolean": bool(data["boolean"])}
    if isinstance(data, dict) and isinstance(data.get("results"), dict):
        # The query's own LIMIT can be higher than max_rows.
        bindings = data["results"].get("bindings", [])
        rows = [
            {var: _term(binding) for var, binding in row.items()}
            for row in bindings[: prepared.max_rows]
        ]
        result = {
            "variables": data.get("head", {}).get("vars", []),
            "rows": rows,
            "row_count": len(rows),
            "query": prepared.text,
        }
        if len(bindings) > len(rows):
            result["truncated"] = True
        return result
    if prepared.form is None:
        return _graph_text(response.text, max_bytes)
    content_type = response.headers.get("content-type") or "no content type"
    raise SparqlError(f"The endpoint returned {content_type} instead of a SPARQL JSON result.")


async def run_query(url: str, prepared: PreparedQuery, timeout: float, max_bytes: int):
    """Send a prepared query to a SPARQL endpoint.

    Args:
        url: The SPARQL endpoint.
        prepared: The checked query.
        timeout: Seconds to wait for the endpoint.
        max_bytes: Graph results are cut after this many characters.

    Returns:
        The result as described in parse_response(), or {"error": ...} on an HTTP error.

    Raises:
        httpx.HTTPError: On network errors and timeouts.
        SparqlError: If the response is not a usable result.
    """
    headers = {"User-Agent": USER_AGENT, "Accept": ACCEPT[prepared.form]}
    async with httpx.AsyncClient(
        timeout=timeout, follow_redirects=True, headers=headers
    ) as client:
        response = await client.post(url, data={"query": prepared.text})
        if response.status_code in (405, 414):
            response = await client.get(url, params={"query": prepared.text})
    logger.info(f"{url} answered HTTP {response.status_code}")
    if response.status_code >= 400:
        return {"error": f"HTTP {response.status_code}: {response.text[:1000]}"}
    return parse_response(response, prepared, max_bytes)
