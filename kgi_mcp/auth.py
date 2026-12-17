# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Bearer token checks for the HTTP transport, with tokens from a TOML file."""

import hmac
import logging
import tomllib
from pathlib import Path

from fastmcp.server.auth import AccessToken, TokenVerifier

logger = logging.getLogger(__name__)


class AuthError(Exception):
    """Access control cannot be set up from the settings."""


def load_tokens(path: Path) -> dict[str, str]:
    """Read the [tokens] table of a token file.

    Args:
        path: The token file.

    Returns:
        Client ID per token.

    Raises:
        AuthError: If the file cannot be read, has no [tokens] table or non-string values.
    """
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except OSError as error:
        raise AuthError(f"Cannot read token file {path}: {error.strerror}")
    except tomllib.TOMLDecodeError as error:
        raise AuthError(f"Invalid TOML in token file {path}: {error}")
    tokens = data.get("tokens")
    if not isinstance(tokens, dict):
        raise AuthError(f"Token file {path} has no [tokens] table")
    if not all(isinstance(client_id, str) for client_id in tokens.values()):
        raise AuthError(f"Token file {path}: every client ID must be a string")
    return tokens


class TokenFileVerifier(TokenVerifier):
    """Accepts the bearer tokens listed in the token file.

    Attributes:
        tokens: Client ID per token, the tokens stored as bytes for compare_digest.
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
        # compare_digest takes only ASCII strings, but any bytes, whatever the client sends.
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


def build_auth(auth_settings: dict) -> TokenVerifier | None:
    """Return the token verifier for the HTTP server, or None with auth.mode none.

    Args:
        auth_settings: The auth section of the settings.

    Raises:
        AuthError: On an unknown auth.mode, or without a usable token file.
    """
    mode = auth_settings["mode"]
    tokens_file = Path(auth_settings["tokens_file"])
    if mode == "none":
        logger.warning("auth.mode is none: the HTTP server accepts requests without a token")
        return None
    if mode != "token":
        raise AuthError(f"auth.mode must be 'token' or 'none', not '{mode}'")
    tokens = load_tokens(tokens_file)
    if not tokens:
        raise AuthError(f"Token file {tokens_file} lists no tokens")
    logger.info(f"Loaded {len(tokens)} client tokens from {tokens_file}")
    return TokenFileVerifier(tokens)
