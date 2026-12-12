# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Merge the registry and the monitor file into one record per knowledge graph."""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TypedDict

from kgi_mcp.fetch import LoadError
from kgi_mcp.monitor import load_monitor
from kgi_mcp.registry import load_registry, local_name

logger = logging.getLogger(__name__)


class KnowledgeGraph(TypedDict):
    """One knowledge graph, merged from the registry and the monitor file.

    Attributes:
        id: Registry ID, e.g. KGR7.
        title: Name from the registry.
        description: Description from the registry, None if missing.
        website: Landing page.
        consortium: NFDI consortium label, or Wikidata IDs if no label is known.
        institutions: Wikidata IDs of the publishing institutions.
        contacts: Wikidata IDs or names of the contacts.
        ontologies: Ontologies or vocabularies the graph uses.
        api_urls: Other APIs of the graph.
        dump_urls: Download URLs of dumps.
        registered_endpoint: Endpoint value as registered, may be a web page or prose.
        sparql_url: SPARQL URL that run_sparql sends queries to, None if unknown.
    """

    id: str
    title: str
    description: str | None
    website: str | None
    consortium: str | None
    institutions: list[str]
    contacts: list[str]
    ontologies: list[str]
    api_urls: list[str]
    dump_urls: list[str]
    registered_endpoint: str | None
    sparql_url: str | None


class KnowledgeGraphSummary(TypedDict):
    """Short description of a knowledge graph, for choosing one.

    Attributes:
        id: Registry ID, e.g. KGR7.
        title: Name from the registry.
        description: Description from the registry, None if missing.
        consortium: NFDI consortium label, or Wikidata IDs if no label is known.
        website: Landing page.
        has_sparql_endpoint: Whether run_sparql can query the graph.
    """

    id: str
    title: str
    description: str | None
    consortium: str | None
    website: str | None
    has_sparql_endpoint: bool


@dataclass
class Catalog:
    """The merged knowledge graphs, as loaded at startup.

    Attributes:
        graphs: Merged records, keyed by registry ID.
        monitor_loaded: Whether the monitor file was available.
        loaded_at: Load time, ISO 8601 in UTC.
    """

    graphs: dict[str, KnowledgeGraph]
    monitor_loaded: bool
    loaded_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )


def summarize(graph: KnowledgeGraph) -> KnowledgeGraphSummary:
    """Return the fields of a graph needed to choose it.

    Args:
        graph: A merged record.
    """
    return KnowledgeGraphSummary(
        id=graph["id"],
        title=graph["title"],
        description=graph["description"],
        consortium=graph["consortium"],
        website=graph["website"],
        has_sparql_endpoint=graph["sparql_url"] is not None,
    )


def http_url(value) -> str | None:
    """Return value if it is an HTTP(S) URL, else None.

    Args:
        value: Any value from the registry or the monitor file.
    """
    if isinstance(value, str) and value.strip().startswith(("http://", "https://")):
        return value.strip()
    return None


def sparql_url(entry: dict) -> str | None:
    """Return the SPARQL URL of a graph, or None.

    Args:
        entry: A monitor entry, or a dict with the registry's endpoint value.
    """
    # Same rule as KnowledgeGraph.probe_url in kgi-interop-monitor.
    return http_url(entry.get("endpoint_url")) or http_url(entry.get("endpoint"))


def wikidata_id(value: str) -> str:
    """Return the Q-ID of a Wikidata IRI; other values unchanged.

    Args:
        value: An IRI or a plain string.
    """
    if value.startswith(("http://www.wikidata.org/entity/", "https://www.wikidata.org/entity/")):
        return local_name(value)
    return value


def _first(values: list[str] | None) -> str | None:
    return values[0] if values else None


def _sort_key(kg_id: str) -> tuple:
    # KGR2 before KGR10
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"(\d+)", kg_id))


def merge(registry: dict[str, dict], monitor: dict[str, dict] | None) -> dict[str, KnowledgeGraph]:
    """Merge registry fields and monitor entries by registry ID.

    Args:
        registry: Fields per graph, from load_registry().
        monitor: Entries per graph from load_monitor(), None if unavailable.

    Returns:
        One record per graph in the registry, sorted by ID.
    """
    graphs = {}
    for kg_id in sorted(registry, key=_sort_key):
        fields = registry[kg_id]
        entry = (monitor or {}).get(kg_id)
        registered_endpoint = _first(fields.get("endpoint"))
        consortia = [wikidata_id(v) for v in fields.get("consortium", [])]
        if entry is not None:
            url = sparql_url(entry)
            consortium = entry.get("consortium") or ", ".join(consortia) or None
        else:
            url = sparql_url({"endpoint": registered_endpoint})
            consortium = ", ".join(consortia) or None
        graphs[kg_id] = KnowledgeGraph(
            id=kg_id,
            title=_first(fields.get("name")) or kg_id,
            description=_first(fields.get("description")),
            website=_first(fields.get("website")),
            consortium=consortium,
            institutions=[wikidata_id(v) for v in fields.get("institution", [])],
            contacts=[wikidata_id(v) for v in fields.get("contact", [])],
            ontologies=fields.get("ontologies", []),
            api_urls=fields.get("api", []),
            dump_urls=fields.get("dumps", []),
            registered_endpoint=registered_endpoint,
            sparql_url=url,
        )
    return graphs


def load_catalog(settings: dict) -> Catalog:
    """Load the registry and the optional monitor file and merge them.

    Args:
        settings: Resolved settings, as returned by config.get_settings().

    Returns:
        The merged knowledge graphs.

    Raises:
        LoadError: If the registry cannot be loaded.
    """
    timeout = settings["sparql"]["timeout"]
    registry = load_registry(settings["registry"]["sparql_url"], timeout)
    try:
        monitor = load_monitor(settings["monitor"]["yaml_url"], timeout)
    except LoadError as error:
        logger.warning(f"{error}. Continuing with the endpoints from the registry.")
        monitor = None
    return Catalog(graphs=merge(registry, monitor), monitor_loaded=monitor is not None)
