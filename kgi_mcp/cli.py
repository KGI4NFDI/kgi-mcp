# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Command line interface of the kgi-mcp server."""

import argparse
import logging
import sys
from pathlib import Path

from kgi_mcp.auth import AuthError, build_auth
from kgi_mcp.catalog import load_catalog
from kgi_mcp.config import ConfigError, get_settings, load_config, resolve_config_path
from kgi_mcp.fetch import LoadError
from kgi_mcp.server import HTTP_OPTIONS, create_server

logger = logging.getLogger(__name__)

TRANSPORTS = ("stdio", "http")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv: Arguments without the program name, None for sys.argv.

    Returns:
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        prog="kgi-mcp",
        description="MCP server for the knowledge graphs of the KGI4NFDI registry.",
    )
    parser.add_argument("--transport", choices=TRANSPORTS, help="stdio (default) or http")
    parser.add_argument("--host", help="Address to bind for HTTP, default 127.0.0.1")
    parser.add_argument("--port", type=int, help="Port for HTTP, default 8000")
    parser.add_argument(
        "--config",
        type=Path,
        help="Path to a config file, defaults to config.toml in the working directory",
    )
    return parser.parse_args(argv)


def init_logger(level: str = "INFO"):
    """Log to stderr; with stdio, stdout carries the MCP messages.

    Args:
        level: Log level.
    """
    logging.basicConfig(
        stream=sys.stderr,
        level=level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    # In stateless HTTP mode the SDK logs "Terminating session: None" after every request.
    logging.getLogger("mcp.server.streamable_http").setLevel(logging.WARNING)


def main(argv: list[str] | None = None):
    """Run the kgi-mcp server until it is stopped.

    Args:
        argv: Arguments without the program name, None for sys.argv.

    Raises:
        SystemExit: On a bad configuration, missing credentials or an unreachable registry.
    """
    init_logger()
    args = parse_args(argv)
    config_path = resolve_config_path(args.config)
    if config_path is None:
        logger.info("No config file, using the packaged defaults")
    else:
        logger.info(f"Using config file {config_path}")
    try:
        settings = get_settings(load_config(config_path), config_path)
        transport = args.transport or settings["server"]["transport"]
        if transport not in TRANSPORTS:
            raise ConfigError(
                f"Unknown transport '{transport}', use one of: {', '.join(TRANSPORTS)}"
            )
        # Check credentials before the slow source loading; stdio is started by the client.
        auth = build_auth(settings["auth"]) if transport == "http" else None
        catalog = load_catalog(settings)
    except (ConfigError, AuthError, LoadError) as error:
        logger.error(f"Not starting: {error}")
        sys.exit(1)
    host = args.host or settings["server"]["host"]
    port = args.port or settings["server"]["port"]
    mcp = create_server(catalog, settings, auth)

    if transport == "stdio":
        mcp.run(transport="stdio", show_banner=False)
    else:
        mcp.run(transport="http", host=host, port=port, show_banner=False, **HTTP_OPTIONS)
