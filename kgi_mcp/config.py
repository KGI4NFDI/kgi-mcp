# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Resolve settings from config.toml and the packaged defaults."""

import tomllib
from importlib import resources
from pathlib import Path

CONFIG_FILE_NAME = "config.toml"
DEFAULTS_FILE = resources.files(__package__).joinpath("resources", "config_defaults.toml")


class ConfigError(Exception):
    """The configuration is missing, broken or has an unknown key."""


def _check_config(config: dict, config_path: Path):
    """Reject an unknown section or key, so a typo does not go unnoticed.

    Args:
        config: The parsed config file.
        config_path: Path of the file, for the message.

    Raises:
        ConfigError: On the first problem found.
    """
    for section, values in config.items():
        if section not in DEFAULTS:
            raise ConfigError(f"Unknown key '{section}' in {config_path}")
        if not isinstance(values, dict):
            raise ConfigError(f"'{section}' in {config_path} must be a table")
        for key in values:
            if key not in DEFAULTS[section]:
                raise ConfigError(f"Unknown key '{section}.{key}' in {config_path}")


def load_defaults() -> dict:
    """Read config_defaults.toml from the package.

    Returns:
        The defaults, keyed by section.

    Raises:
        ConfigError: If the file is missing or broken.
    """
    try:
        with DEFAULTS_FILE.open("rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"Cannot read the packaged defaults ({DEFAULTS_FILE.name}): {error}")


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
        ConfigError: If the file does not exist, is not valid TOML or has an unknown key.
    """
    if config_path is None:
        return {}
    if not config_path.is_file():
        raise ConfigError(f"Config file not found: {config_path}")
    try:
        with open(config_path, "rb") as f:
            config = tomllib.load(f)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"Invalid config file {config_path}: {error}")
    _check_config(config, config_path)
    return config


def get_settings(config: dict, config_path: Path | None = None) -> dict:
    """Merge the config file into the defaults.

    Args:
        config: The parsed config file, as returned by load_config().
        config_path: Path of the config file, None if there is none.

    Returns:
        All settings, keyed by section and name; auth.tokens_file as a Path.
    """
    settings = {
        section: {**defaults, **config.get(section, {})} for section, defaults in DEFAULTS.items()
    }
    # A relative token file lies next to the config file, so --config works from any directory.
    base = config_path.parent if config_path is not None else Path.cwd()
    settings["auth"]["tokens_file"] = base / settings["auth"]["tokens_file"]
    return settings
