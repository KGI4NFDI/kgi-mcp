# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Bearer token checks for the HTTP transport, with tokens from a TOML file."""

import hmac
import logging
import sys
import tomllib
from pathlib import Path

from fastmcp.server.auth import AccessToken, TokenVerifier

from kgi_mcp.config import ENV_PREFIX, access_settings

logger = logging.getLogger(__name__)


class TokenFileError(Exception):
    """The token file is missing, unreadable or malformed."""


def load_tokens(path: Path) -> dict[str, str]:
    """Read the [tokens] table of a token file.

    Args:
        path: The token file.

    Returns:
        Client ID per token.

    Raises:
        TokenFileError: If the file cannot be read, has no [tokens] table or non-string values.
    """
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except OSError as error:
        raise TokenFileError(f"Cannot read token file {path}: {error.strerror}")
    except tomllib.TOMLDecodeError as error:
        raise TokenFileError(f"Invalid TOML in token file {path}: {error}")
    tokens = data.get("tokens")
    if not isinstance(tokens, dict):
        raise TokenFileError(f"Token file {path} has no [tokens] table")
    if not all(isinstance(client_id, str) for client_id in tokens.values()):
        raise TokenFileError(f"Token file {path}: every client ID must be a string")
    return tokens


class TokenFileVerifier(TokenVerifier):
    """Accepts the bearer tokens listed in the token file.

    Attributes:
        tokens: Client ID per token.
    """

    def __init__(self, tokens: dict[str, str]):
        """Store the tokens.

        Args:
            tokens: Client ID per token, as returned by load_tokens().
        """
        super().__init__()
        self.tokens = {token.encode(): client_id for token, client_id in tokens.items()}

    async def verify_token(self, token: str) -> AccessToken | None:
        """Return an access token for a known bearer token, else None.

        Args:
            token: The bearer token from the request.
        """
        given = token.encode()
        client_id = None
        # Compare against every entry so the timing does not reveal which one matched.
        for known, known_client in self.tokens.items():
            if hmac.compare_digest(given, known):
                client_id = known_client
        if client_id is None:
            logger.warning("Rejected a request with an unknown token")
            return None
        logger.info(f"Request from client {client_id}")
        return AccessToken(token=token, client_id=client_id, scopes=[])


def build_auth(transport: str) -> TokenVerifier | None:
    """Return the token verifier for a transport, or None if no check applies.

    Args:
        transport: stdio or http.

    Returns:
        A TokenFileVerifier for HTTP, None for stdio or with KGI_MCP_AUTH=none.

    Raises:
        SystemExit: If HTTP is started without a usable token file and without KGI_MCP_AUTH=none.
    """
    if transport == "stdio":
        return None
    mode, tokens_file = access_settings()
    if mode == "none":
        logger.warning(f"{ENV_PREFIX}AUTH=none: the HTTP server accepts requests without a token")
        return None
    if mode != "token":
        _exit(f"{ENV_PREFIX}AUTH must be 'token' or 'none', not '{mode}'")
    if tokens_file is None:
        _exit(
            f"The HTTP transport needs a token file: set {ENV_PREFIX}TOKENS_FILE, "
            f"or {ENV_PREFIX}AUTH=none for local development"
        )
    try:
        tokens = load_tokens(Path(tokens_file))
    except TokenFileError as error:
        _exit(str(error))
    if not tokens:
        _exit(f"Token file {tokens_file} lists no tokens")
    logger.info(f"Loaded {len(tokens)} client tokens from {tokens_file}")
    return TokenFileVerifier(tokens)


def _exit(message: str):
    logger.error(message)
    sys.exit(message)
