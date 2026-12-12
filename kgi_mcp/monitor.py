# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Load the working SPARQL URLs from the knowledge_graphs.yaml of kgi-interop-monitor."""

import logging

import yaml

from kgi_mcp.fetch import LoadError, fetch_text

logger = logging.getLogger(__name__)


def load_monitor(location: str, timeout: float) -> dict[str, dict]:
    """Read the kgs table of the monitor file.

    Args:
        location: URL or local path of knowledge_graphs.yaml.
        timeout: Seconds to wait for a remote file.

    Returns:
        The entry of each graph, keyed by registry ID.

    Raises:
        LoadError: If the file cannot be read or has no kgs table.
    """
    try:
        data = yaml.safe_load(fetch_text(location, timeout))
    except yaml.YAMLError as error:
        raise LoadError(f"Invalid YAML in {location}: {error}")
    kgs = data.get("kgs") if isinstance(data, dict) else None
    if not isinstance(kgs, dict):
        raise LoadError(f"No kgs table in {location}")
    entries = {str(kg_id): entry for kg_id, entry in kgs.items() if isinstance(entry, dict)}
    logger.info(f"Loaded {len(entries)} entries from the monitor file")
    return entries
