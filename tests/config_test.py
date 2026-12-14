# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Tests for resolving settings from the config file and the packaged defaults."""

import logging
import tomllib
from pathlib import Path

import pytest

from kgi_mcp.config import (
    DEFAULTS,
    access_settings,
    get_settings,
    load_config,
    resolve_config_path,
)

EXAMPLE_FILE = Path(__file__).parent.parent / "config.toml.example"


def write_config(tmp_path, text):
    path = tmp_path / "config.toml"
    path.write_text(text)
    return path


def test_defaults_without_file():
    assert get_settings({}) == DEFAULTS


def test_file_overrides_defaults():
    settings = get_settings({"sparql": {"timeout": 10}, "server": {"host": "0.0.0.0"}})
    assert settings["sparql"]["timeout"] == 10
    assert settings["server"]["host"] == "0.0.0.0"
    assert settings["sparql"]["max_rows"] == DEFAULTS["sparql"]["max_rows"]


def test_falsy_file_value_still_wins():
    assert get_settings({"sparql": {"max_rows": 0}})["sparql"]["max_rows"] == 0


def test_old_environment_variable_ignored(monkeypatch):
    monkeypatch.setenv("KGI_MCP_SPARQL_TIMEOUT", "60")
    assert get_settings({}) == DEFAULTS


@pytest.mark.parametrize(
    "text, expected",
    [
        ("[sparq]\ntimeout = 5\n", "Unknown key 'sparq'"),
        ("[sparql]\ntimout = 5\n", "Unknown key 'sparql.timout'"),
        ("timeout = 5\n", "Unknown key 'timeout'"),
        ("sparql = 5\n", "'sparql' in"),
    ],
)
def test_bad_config_file_exits(tmp_path, text, expected):
    path = write_config(tmp_path, text)
    with pytest.raises(SystemExit) as raised:
        load_config(path)
    assert expected in str(raised.value)
    assert str(path) in str(raised.value)


def test_config_file_from_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert resolve_config_path(None) is None
    (tmp_path / "config.toml").write_text("[sparql]\ntimeout = 5\n")
    assert resolve_config_path(None) == tmp_path / "config.toml"


def test_given_path_passed_through_unchanged(tmp_path):
    path = tmp_path / "missing.toml"
    assert resolve_config_path(path) == path


def test_missing_config_file_exits(tmp_path):
    with pytest.raises(SystemExit):
        load_config(tmp_path / "missing.toml")


def test_invalid_config_file_exits(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("[sparql\ntimeout = ")
    with pytest.raises(SystemExit):
        load_config(path)


def test_access_settings_in_config_file_ignored(tmp_path, caplog):
    path = tmp_path / "config.toml"
    path.write_text('auth = "none"\n\n[server]\nport = 9000\ntokens_file = "tokens.toml"\n')
    with caplog.at_level(logging.WARNING, logger="kgi_mcp.config"):
        config = load_config(path)
    assert config == {"server": {"port": 9000}}
    assert "'auth'" in caplog.text
    assert "'server.tokens_file'" in caplog.text


def test_access_settings_from_environment(monkeypatch):
    assert access_settings() == ("token", None)
    monkeypatch.setenv("KGI_MCP_AUTH", " None ")
    monkeypatch.setenv("KGI_MCP_TOKENS_FILE", "tokens.toml")
    assert access_settings() == ("none", "tokens.toml")


def test_example_matches_defaults_except_transport():
    with open(EXAMPLE_FILE, "rb") as f:
        example = tomllib.load(f)
    assert example["server"].pop("transport") == "http"
    assert DEFAULTS["server"]["transport"] == "stdio"
    expected = {section: dict(values) for section, values in DEFAULTS.items()}
    del expected["server"]["transport"]
    assert example == expected
