# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Resolve settings from config.toml and the defaults; access settings from the environment."""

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


def _exit(message: str):
    logger.error(message)
    sys.exit(message)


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
        _exit(f"Cannot read the packaged defaults ({DEFAULTS_FILE_NAME}): {error}")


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
        SystemExit: If the file does not exist, is not valid TOML or has an unknown key.
    """
    if config_path is None:
        return {}
    if not config_path.is_file():
        _exit(f"Config file not found: {config_path}")
    try:
        with open(config_path, "rb") as f:
            config = tomllib.load(f)
    except tomllib.TOMLDecodeError as error:
        _exit(f"Invalid config file {config_path}: {error}")
    config = _drop_access_settings(config)
    _check_config(config, config_path)
    return config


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


def _check_config(config: dict, config_path: Path):
    """Exit on an unknown section or key, so a typo does not go unnoticed.

    Args:
        config: The parsed config file without access settings.
        config_path: Path of the file, for the message.

    Raises:
        SystemExit: On the first problem found.
    """
    for section, values in config.items():
        if section not in DEFAULTS:
            _exit(f"Unknown key '{section}' in {config_path}")
        if not isinstance(values, dict):
            _exit(f"'{section}' in {config_path} must be a table")
        for key in values:
            if key not in DEFAULTS[section]:
                _exit(f"Unknown key '{section}.{key}' in {config_path}")


def get_settings(config: dict) -> dict:
    """Merge the config file into the defaults.

    Args:
        config: The parsed config file, as returned by load_config().

    Returns:
        All settings, keyed by section and name.
    """
    return {
        section: {**defaults, **config.get(section, {})} for section, defaults in DEFAULTS.items()
    }


def access_settings() -> tuple[str, str | None]:
    """Read the access settings from the environment.

    Returns:
        The auth mode (lower case, default token) and the token file path or None.
    """
    mode = os.environ.get(f"{ENV_PREFIX}AUTH", "token").strip().lower()
    tokens_file = os.environ.get(f"{ENV_PREFIX}TOKENS_FILE") or None
    return mode, tokens_file
