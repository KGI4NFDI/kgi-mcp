# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Tests for resolving settings from the config file and the packaged defaults."""

import tomllib
from pathlib import Path

import pytest

from kgi_mcp.config import (
    DEFAULTS,
    ConfigError,
    get_settings,
    load_config,
    resolve_config_path,
)

EXAMPLE_FILE = Path(__file__).parent.parent / "config.toml.example"


def write_config(tmp_path, text):
    path = tmp_path / "config.toml"
    path.write_text(text)
    return path


def without_tokens_file(settings):
    return {section: dict(values) for section, values in settings.items()} | {
        "auth": {k: v for k, v in settings["auth"].items() if k != "tokens_file"}
    }


def test_defaults_without_file():
    assert without_tokens_file(get_settings({})) == without_tokens_file(DEFAULTS)


def test_file_overrides_defaults():
    settings = get_settings({"sparql": {"timeout": 10}, "server": {"host": "0.0.0.0"}})
    assert settings["sparql"]["timeout"] == 10
    assert settings["server"]["host"] == "0.0.0.0"
    assert settings["sparql"]["max_rows"] == DEFAULTS["sparql"]["max_rows"]


def test_falsy_file_value_still_wins():
    assert get_settings({"sparql": {"max_rows": 0}})["sparql"]["max_rows"] == 0


def test_environment_variables_ignored(monkeypatch):
    monkeypatch.setenv("KGI_MCP_SPARQL_TIMEOUT", "60")
    monkeypatch.setenv("KGI_MCP_AUTH", "none")
    settings = get_settings({})
    assert settings["sparql"]["timeout"] == DEFAULTS["sparql"]["timeout"]
    assert settings["auth"]["mode"] == "token"


def test_tokens_file_relative_to_working_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert get_settings({})["auth"]["tokens_file"] == tmp_path / "tokens.toml"


def test_tokens_file_relative_to_config_file(tmp_path):
    config_path = tmp_path / "etc" / "config.toml"
    settings = get_settings({"auth": {"tokens_file": "secrets/tokens.toml"}}, config_path)
    assert settings["auth"]["tokens_file"] == tmp_path / "etc" / "secrets" / "tokens.toml"


def test_absolute_tokens_file_kept(tmp_path):
    tokens_file = tmp_path / "tokens.toml"
    settings = get_settings({"auth": {"tokens_file": str(tokens_file)}}, Path("/elsewhere/c.toml"))
    assert settings["auth"]["tokens_file"] == tokens_file


@pytest.mark.parametrize(
    "text, expected",
    [
        ("[sparq]\ntimeout = 5\n", "Unknown key 'sparq'"),
        ("[sparql]\ntimout = 5\n", "Unknown key 'sparql.timout'"),
        ("timeout = 5\n", "Unknown key 'timeout'"),
        ("sparql = 5\n", "'sparql' in"),
    ],
)
def test_bad_config_file_rejected(tmp_path, text, expected):
    path = write_config(tmp_path, text)
    with pytest.raises(ConfigError) as raised:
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


def test_missing_config_file_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "missing.toml")


def test_invalid_config_file_rejected(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("[sparql\ntimeout = ")
    with pytest.raises(ConfigError):
        load_config(path)


def test_auth_settings_read_from_config_file(tmp_path):
    path = write_config(tmp_path, '[auth]\nmode = "none"\ntokens_file = "t.toml"\n')
    assert load_config(path) == {"auth": {"mode": "none", "tokens_file": "t.toml"}}


def test_example_matches_defaults_except_transport():
    with open(EXAMPLE_FILE, "rb") as f:
        example = tomllib.load(f)
    assert example["server"].pop("transport") == "http"
    assert DEFAULTS["server"]["transport"] == "stdio"
    expected = {section: dict(values) for section, values in DEFAULTS.items()}
    del expected["server"]["transport"]
    assert example == expected
