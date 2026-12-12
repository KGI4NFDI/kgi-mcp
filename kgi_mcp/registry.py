# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Load the registry metadata from its SPARQL endpoint."""

import json
import logging
from collections import defaultdict
from importlib import resources

from kgi_mcp.fetch import LoadError, fetch_text, is_remote

logger = logging.getLogger(__name__)

QUERY_FILE_NAME = "registry_query.rq"


def load_query() -> str:
    """Return the packaged registry query."""
    return resources.files(__package__).joinpath(QUERY_FILE_NAME).read_text(encoding="utf-8")


def local_name(iri: str) -> str:
    """Return the part of an IRI after the last slash or hash.

    Args:
        iri: An IRI such as http://kgi.services.base4nfdi.de/entity/KGR7.
    """
    return iri.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]


def load_registry(location: str, timeout: float) -> dict[str, dict[str, list[str]]]:
    """Run the registry query and group its rows by graph.

    Args:
        location: Registry SPARQL endpoint, or a local file with a saved JSON result.
        timeout: Seconds to wait for the endpoint.

    Returns:
        Per registry ID, the values of each field, in result order.

    Raises:
        LoadError: If the endpoint fails or returns no usable result.
    """
    if is_remote(location):
        text = fetch_text(
            location,
            timeout,
            form={"query": load_query()},
            headers={"Accept": "application/sparql-results+json"},
        )
    else:
        text = fetch_text(location, timeout)
    try:
        bindings = json.loads(text)["results"]["bindings"]
    except (ValueError, KeyError, TypeError) as error:
        raise LoadError(f"The registry returned no SPARQL JSON result: {error}")

    graphs = defaultdict(lambda: defaultdict(list))
    for row in bindings:
        try:
            kg_id = local_name(row["kg"]["value"])
            field = row["field"]["value"]
            value = row["value"]["value"]
        except (KeyError, TypeError):
            logger.warning(f"Skipping incomplete registry row: {row}")
            continue
        if value not in graphs[kg_id][field]:
            graphs[kg_id][field].append(value)
    if not graphs:
        raise LoadError(f"The registry at {location} returned no knowledge graphs")
    logger.info(f"Loaded {len(graphs)} knowledge graphs from the registry")
    return {kg_id: dict(fields) for kg_id, fields in graphs.items()}
