# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Tests for the command line: parsing, precedence over the config file and startup checks."""

from pathlib import Path

import pytest

from kgi_mcp import cli
from kgi_mcp.auth import TokenFileVerifier

TOKEN = "s3cr3t-token_for-tests"


class FakeServer:
    """Stands in for the FastMCP server and records how it would be run."""

    def __init__(self, auth):
        self.auth = auth
        self.run_kwargs = None

    def run(self, **kwargs):
        self.run_kwargs = kwargs


@pytest.fixture()
def fake_server(monkeypatch):
    created = []

    def create_server(catalog, settings, auth=None):
        created.append(FakeServer(auth))
        return created[-1]

    monkeypatch.setattr(cli, "create_server", create_server)
    return created


@pytest.fixture()
def write_config(tmp_path, data_server):
    """Write a config.toml that loads the sources from the local test server."""

    def write(extra=""):
        path = tmp_path / "config.toml"
        path.write_text(
            f'[registry]\nsparql_url = "{data_server.url_for("/registry")}"\n\n'
            f'[monitor]\nyaml_url = "{data_server.url_for("/knowledge_graphs.yaml")}"\n\n'
            f"{extra}"
        )
        return path

    return write


@pytest.fixture()
def tokens_file(tmp_path):
    path = tmp_path / "tokens.toml"
    path.write_text(f'[tokens]\n{TOKEN} = "alice"\n')
    return path


def test_parse_args_converts_types():
    args = cli.parse_args(["--transport", "http", "--port", "9000", "--config", "c.toml"])
    assert args.transport == "http"
    assert args.port == 9000
    assert args.config == Path("c.toml")


@pytest.mark.parametrize("argv", [["--transport", "sse"], ["--port", "abc"]])
def test_parse_args_rejects_bad_values(argv):
    with pytest.raises(SystemExit) as raised:
        cli.parse_args(argv)
    assert raised.value.code == 2


def test_stdio_needs_no_token_file(write_config, fake_server):
    cli.main(["--config", str(write_config()), "--transport", "stdio"])
    assert fake_server[0].run_kwargs == {"transport": "stdio", "show_banner": False}
    assert fake_server[0].auth is None


def test_http_with_token_file(write_config, tokens_file, fake_server):
    cli.main(["--config", str(write_config()), "--transport", "http"])
    kwargs = fake_server[0].run_kwargs
    assert kwargs["transport"] == "http"
    assert (kwargs["host"], kwargs["port"]) == ("127.0.0.1", 8000)
    assert kwargs["stateless_http"] is True
    assert isinstance(fake_server[0].auth, TokenFileVerifier)


def test_command_line_overrides_config_file(write_config, tokens_file, fake_server):
    config = write_config('[server]\ntransport = "http"\nhost = "0.0.0.0"\nport = 9000\n')
    cli.main(["--config", str(config), "--port", "9100"])
    kwargs = fake_server[0].run_kwargs
    assert (kwargs["transport"], kwargs["host"], kwargs["port"]) == ("http", "0.0.0.0", 9100)


def test_http_without_token_file_exits_before_loading(
    write_config, data_server, fake_server, caplog
):
    with pytest.raises(SystemExit) as raised:
        cli.main(["--config", str(write_config()), "--transport", "http"])
    assert raised.value.code == 1
    assert "Not starting: Cannot read token file" in caplog.text
    assert data_server.log == []
    assert fake_server == []


def test_unknown_transport_in_config_file_exits(write_config, fake_server, caplog):
    config = write_config('[server]\ntransport = "sse"\n')
    with pytest.raises(SystemExit) as raised:
        cli.main(["--config", str(config)])
    assert raised.value.code == 1
    assert "Unknown transport 'sse'" in caplog.text


def test_unreachable_registry_exits(tmp_path, fake_server, caplog):
    config = tmp_path / "config.toml"
    config.write_text(f'[registry]\nsparql_url = "{tmp_path / "missing.json"}"\n')
    with pytest.raises(SystemExit) as raised:
        cli.main(["--config", str(config), "--transport", "stdio"])
    assert raised.value.code == 1
    assert "Not starting: Cannot read" in caplog.text
    assert "missing.json" in caplog.text
    assert fake_server == []
