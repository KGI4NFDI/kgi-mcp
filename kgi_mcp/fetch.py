# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Read the registry and monitor data from a URL or a local file."""

from pathlib import Path

import httpx

from kgi_mcp import USER_AGENT


class LoadError(Exception):
    """Data could not be fetched or has an unexpected format."""


def is_remote(location: str) -> bool:
    """True if location is an HTTP(S) URL.

    Args:
        location: URL or local file path.
    """
    return location.startswith(("http://", "https://"))


def fetch_text(
    location: str, timeout: float, query: str | None = None, headers: dict | None = None
) -> str:
    """Fetch a URL, or read a local file.

    Args:
        location: URL or local file path.
        timeout: Seconds to wait for a remote location.
        query: SPARQL query; if given, a URL is requested with POST.
        headers: Extra request headers.

    Returns:
        The response body or the file content.

    Raises:
        LoadError: If the request fails or the file cannot be read.
    """
    if not is_remote(location):
        try:
            return Path(location).read_text(encoding="utf-8")
        except OSError as error:
            raise LoadError(f"Cannot read {location}: {error.strerror}")
    headers = {"User-Agent": USER_AGENT, **(headers or {})}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            if query is None:
                response = client.get(location, headers=headers)
            else:
                # The SPARQL protocol sends a query by POST as the form field query.
                response = client.post(location, data={"query": query}, headers=headers)
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise LoadError(f"Cannot load {location}: {error}")
    return response.text
