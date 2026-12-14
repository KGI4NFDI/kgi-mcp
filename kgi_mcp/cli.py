# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Command line interface: the serve subcommand."""

import argparse
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

from kgi_mcp.auth import build_auth
from kgi_mcp.catalog import load_catalog
from kgi_mcp.config import get_settings, load_config, resolve_config_path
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
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Run the MCP server")
    serve.add_argument("--transport", choices=TRANSPORTS, help="stdio (default) or http")
    serve.add_argument("--host", help="Address to bind for HTTP, default 127.0.0.1")
    serve.add_argument("--port", type=int, help="Port for HTTP, default 8000")
    serve.add_argument(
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


def serve(args: argparse.Namespace):
    """Load the catalog and run the server until it is stopped.

    Args:
        args: The parsed serve arguments.

    Raises:
        SystemExit: On a bad configuration, missing credentials or an unreachable registry.
    """
    config_path = resolve_config_path(args.config)
    if config_path is None:
        logger.info("No config file, using the packaged defaults")
    else:
        logger.info(f"Using config file {config_path}")
    settings = get_settings(load_config(config_path))
    server_settings = settings["server"]
    transport = args.transport or server_settings["transport"]
    if transport not in TRANSPORTS:
        sys.exit(f"Unknown transport '{transport}', use one of: {', '.join(TRANSPORTS)}")
    host = args.host or server_settings["host"]
    port = args.port or server_settings["port"]

    # Check credentials before the slow source loading.
    auth = build_auth(transport)
    try:
        catalog = load_catalog(settings)
    except LoadError as error:
        message = f"Cannot load the registry, not starting: {error}"
        logger.error(message)
        sys.exit(message)
    mcp = create_server(catalog, settings, auth)

    if transport == "stdio":
        mcp.run(transport="stdio", show_banner=False)
    else:
        mcp.run(transport="http", host=host, port=port, show_banner=False, **HTTP_OPTIONS)


def run(argv: list[str] | None = None):
    """Entry point of the kgi-mcp command.

    Args:
        argv: Arguments without the program name, None for sys.argv.
    """
    # Only .env in the working directory; variables already set in the shell win.
    load_dotenv(Path.cwd() / ".env")
    init_logger()
    args = parse_args(argv)
    if args.command == "serve":
        serve(args)


if __name__ == "__main__":
    run()
