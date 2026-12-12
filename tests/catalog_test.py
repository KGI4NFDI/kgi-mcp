# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Tests for loading the registry and the monitor file and merging them."""

import pytest

from kgi_mcp.catalog import load_catalog
from kgi_mcp.fetch import LoadError


def test_all_registry_graphs_loaded(catalog):
    assert list(catalog.graphs) == ["KGR1", "KGR4", "KGR9", "KGR11", "KGR85"]
    assert catalog.monitor_loaded


def test_endpoint_url_overrides_endpoint(catalog):
    kgr9 = catalog.graphs["KGR9"]
    assert kgr9["registered_endpoint"] == "https://www.govdata.de/web/guest/sparql-assistent"
    assert kgr9["sparql_url"] == "https://www.govdata.de/sparql"


def test_prose_endpoint_has_no_sparql_url(catalog):
    kgr11 = catalog.graphs["KGR11"]
    assert kgr11["registered_endpoint"] == "not available anymore"
    assert kgr11["sparql_url"] is None


def test_consortium_label_from_monitor(catalog):
    assert catalog.graphs["KGR4"]["consortium"] == "NFDI4DataScience"
    assert catalog.graphs["KGR4"]["institutions"] == ["Q1485220"]


def test_registry_only(settings, tmp_path):
    settings["monitor"]["yaml_url"] = str(tmp_path / "missing.yaml")
    catalog = load_catalog(settings)
    assert not catalog.monitor_loaded
    assert len(catalog.graphs) == 5
    # Without the monitor the registered query page is all there is.
    assert catalog.graphs["KGR9"]["sparql_url"] == (
        "https://www.govdata.de/web/guest/sparql-assistent"
    )
    assert catalog.graphs["KGR11"]["sparql_url"] is None
    assert catalog.graphs["KGR4"]["consortium"] == "Q108542422"


def test_registry_unavailable(settings, tmp_path):
    settings["registry"]["sparql_url"] = str(tmp_path / "missing.json")
    with pytest.raises(LoadError):
        load_catalog(settings)
