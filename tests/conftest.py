# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Shared fixtures: registry and monitor data served by pytest-httpserver, and the catalog."""

import copy
import json
import os
from pathlib import Path

import pytest

from kgi_mcp.catalog import load_catalog
from kgi_mcp.config import DEFAULTS, ENV_PREFIX

DATA_DIR = Path(__file__).parent


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in list(os.environ):
        if name.startswith(ENV_PREFIX):
            monkeypatch.delenv(name)


@pytest.fixture()
def registry_response() -> dict:
    return json.loads((DATA_DIR / "registry_response.json").read_text(encoding="utf-8"))


@pytest.fixture()
def data_server(httpserver, registry_response):
    httpserver.expect_request("/registry", method="POST").respond_with_json(
        registry_response, content_type="application/sparql-results+json"
    )
    httpserver.expect_request("/knowledge_graphs.yaml").respond_with_data(
        (DATA_DIR / "knowledge_graphs.yaml").read_text(encoding="utf-8"),
        content_type="text/yaml",
    )
    return httpserver


@pytest.fixture()
def settings(data_server) -> dict:
    settings = copy.deepcopy(DEFAULTS)
    settings["registry"]["sparql_url"] = data_server.url_for("/registry")
    settings["monitor"]["yaml_url"] = data_server.url_for("/knowledge_graphs.yaml")
    settings["sparql"]["timeout"] = 5
    return settings


@pytest.fixture()
def catalog(settings):
    return load_catalog(settings)
