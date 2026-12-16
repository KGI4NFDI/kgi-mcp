# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Read the registry and monitor data from a URL or a local file."""

from pathlib import Path

import httpx

from kgi_mcp import USER_AGENT


class LoadError(Exception):
    """Data could not be fetched or has an unexpected format."""


def _request(method: str, url: str, timeout: float, **kwargs) -> str:
    """Send an HTTP request and return the response body.

    Args:
        method: GET or POST.
        url: The URL.
        timeout: Seconds to wait for the answer.
        **kwargs: Passed to httpx, e.g. data or headers.

    Raises:
        LoadError: If the request fails or the status is an error.
    """
    try:
        with httpx.Client(
            timeout=timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            response = client.request(method, url, **kwargs)
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise LoadError(f"Cannot load {url}: {error}")
    return response.text


def is_remote(location: str) -> bool:
    """True if location is an HTTP(S) URL.

    Args:
        location: URL or local file path.
    """
    return location.startswith(("http://", "https://"))


def fetch_text(location: str, timeout: float) -> str:
    """Fetch a URL with GET, or read a local file.

    Args:
        location: URL or local file path.
        timeout: Seconds to wait for a URL.

    Returns:
        The response body or the file content.

    Raises:
        LoadError: If the request fails or the file cannot be read.
    """
    if is_remote(location):
        return _request("GET", location, timeout)
    try:
        return Path(location).read_text(encoding="utf-8")
    except OSError as error:
        raise LoadError(f"Cannot read {location}: {error.strerror}")


def query_endpoint(url: str, query: str, timeout: float) -> str:
    """Send a SPARQL query by POST and return the JSON result as text.

    Args:
        url: SPARQL endpoint.
        query: The query.
        timeout: Seconds to wait for the endpoint.

    Raises:
        LoadError: If the request fails.
    """
    # The SPARQL protocol sends a query by POST as the form field query.
    return _request(
        "POST",
        url,
        timeout,
        data={"query": query},
        headers={"Accept": "application/sparql-results+json"},
    )
