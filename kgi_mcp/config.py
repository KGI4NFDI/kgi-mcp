# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Resolve settings from the config file, the environment and the packaged defaults."""

import logging
import os
import sys
import tomllib
from importlib import resources
from pathlib import Path

logger = logging.getLogger(__name__)

CONFIG_FILE_NAME = "config.toml"
DEFAULTS_FILE_NAME = "config_defaults.toml"
ENV_PREFIX = "KGI_MCP_"
# Access settings come from the environment only, see access_settings().
ACCESS_KEYS = ("auth", "tokens_file")


def load_defaults() -> dict:
    """Read config_defaults.toml from the package.

    Returns:
        The defaults, keyed by section.

    Raises:
        SystemExit: If the file is missing or broken.
    """
    try:
        with resources.files(__package__).joinpath(DEFAULTS_FILE_NAME).open("rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as error:
        message = f"Cannot read the packaged defaults ({DEFAULTS_FILE_NAME}): {error}"
        logger.error(message)
        sys.exit(message)


DEFAULTS = load_defaults()


def resolve_config_path(config_path: Path | None) -> Path | None:
    """Return the config file to use, or None.

    Args:
        config_path: Path from --config, None if not given.

    Returns:
        The given path unchanged, else config.toml in the working directory if it exists.
    """
    if config_path is not None:
        return config_path
    candidate = Path.cwd() / CONFIG_FILE_NAME
    return candidate if candidate.is_file() else None


def load_config(config_path: Path | None) -> dict:
    """Read the TOML config file.

    Args:
        config_path: Path to the file, None for no config file.

    Returns:
        The parsed file, an empty dict without a path.

    Raises:
        SystemExit: If the file does not exist or is not valid TOML.
    """
    if config_path is None:
        return {}
    if not config_path.is_file():
        message = f"Config file not found: {config_path}"
        logger.error(message)
        sys.exit(message)
    try:
        with open(config_path, "rb") as f:
            config = tomllib.load(f)
    except tomllib.TOMLDecodeError as error:
        message = f"Invalid config file {config_path}: {error}"
        logger.error(message)
        sys.exit(message)
    return _drop_access_settings(config)


def _drop_access_settings(config: dict) -> dict:
    """Remove access settings from a parsed config file, with a warning.

    Args:
        config: The parsed config file.

    Returns:
        The config without access settings.
    """
    cleaned = {}
    for key, value in config.items():
        if key in ACCESS_KEYS:
            _warn_ignored(key)
            continue
        if isinstance(value, dict):
            for sub_key in [k for k in value if k in ACCESS_KEYS]:
                _warn_ignored(f"{key}.{sub_key}")
            value = {k: v for k, v in value.items() if k not in ACCESS_KEYS}
        cleaned[key] = value
    return cleaned


def _warn_ignored(key: str):
    logger.warning(
        f"Ignoring '{key}' in the config file: access settings are read only from "
        f"{ENV_PREFIX}AUTH and {ENV_PREFIX}TOKENS_FILE."
    )


def get_settings(config: dict) -> dict:
    """Resolve every setting from config file, environment and defaults, in that order.

    Args:
        config: The parsed config file, as returned by load_config().

    Returns:
        All settings, keyed by section and name.

    Raises:
        SystemExit: If an environment variable has a value of the wrong type.
    """
    settings = {}
    for section, defaults in DEFAULTS.items():
        file_section = config.get(section, {})
        settings[section] = {}
        for key, default in defaults.items():
            env_name = f"{ENV_PREFIX}{section.upper()}_{key.upper()}"
            if file_section.get(key) is not None:
                value = file_section[key]
            elif env_name in os.environ:
                try:
                    value = type(default)(os.environ[env_name])
                except ValueError:
                    message = f"{env_name} must be of type {type(default).__name__}"
                    logger.error(message)
                    sys.exit(message)
            else:
                value = default
            settings[section][key] = value
    return settings


def access_settings() -> tuple[str, str | None]:
    """Read the access settings from the environment.

    Returns:
        The auth mode (lower case, default token) and the token file path or None.
    """
    mode = os.environ.get(f"{ENV_PREFIX}AUTH", "token").strip().lower()
    tokens_file = os.environ.get(f"{ENV_PREFIX}TOKENS_FILE") or None
    return mode, tokens_file
