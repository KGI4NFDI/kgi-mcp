# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""MCP server for choosing and querying the knowledge graphs of the KGI4NFDI registry."""

from importlib.metadata import version

__version__ = version("kgi-mcp")

USER_AGENT = f"kgi-mcp/{__version__}"
