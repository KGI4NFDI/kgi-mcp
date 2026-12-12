# SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
# SPDX-FileContributor: Benjamin Wolff
# SPDX-License-Identifier: MIT

"""Tests for the read-only check, the LIMIT handling and the row cap."""

import httpx
import pytest

from kgi_mcp.sparql import QueryError, parse_response, prepare_query


def test_limit_appended_to_select():
    prepared = prepare_query("SELECT ?s WHERE { ?s ?p ?o }", 50)
    assert prepared.form == "SELECT"
    assert prepared.text == "SELECT ?s WHERE { ?s ?p ?o }\nLIMIT 50"


def test_existing_limit_kept():
    query = "SELECT ?s WHERE { ?s ?p ?o } LIMIT 5"
    assert prepare_query(query, 50).text == query


def test_limit_appended_after_trailing_comment():
    prepared = prepare_query("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o } # all", 10)
    assert prepared.form == "CONSTRUCT"
    assert prepared.text.endswith("# all\nLIMIT 10")


def test_ask_unchanged():
    prepared = prepare_query("ASK { ?s ?p ?o }", 50)
    assert prepared.form == "ASK"
    assert prepared.text == "ASK { ?s ?p ?o }"


@pytest.mark.parametrize(
    "query",
    [
        "INSERT DATA { <http://ex.org/a> <http://ex.org/b> <http://ex.org/c> }",
        "PREFIX ex: <http://ex.org/>\nDELETE WHERE { ?s ex:p ?o }",
        "PREFIX ex: <http://ex.org/> DELETE WHERE { ?s ex:p ?o }",
        "DROP ALL",
        "",
        "   \n ",
    ],
)
def test_updates_and_empty_rejected(query):
    with pytest.raises(QueryError):
        prepare_query(query, 50)


def test_vendor_select_passed_through():
    query = "SELECT ?x count(?y) AS ?n WHERE { ?x ?p ?y } GROUP BY ?x"
    prepared = prepare_query(query, 50)
    assert prepared.text == query
    assert prepared.form == "SELECT"


def _select_response(n: int) -> httpx.Response:
    bindings = [{"s": {"type": "uri", "value": f"http://ex.org/{i}"}} for i in range(n)]
    return httpx.Response(200, json={"head": {"vars": ["s"]}, "results": {"bindings": bindings}})


def test_rows_capped_despite_higher_limit():
    prepared = prepare_query("SELECT ?s WHERE { ?s ?p ?o } LIMIT 1000", 2)
    assert prepared.text.endswith("LIMIT 1000")
    result = parse_response(_select_response(5), prepared, 50000)
    assert result["rows"] == [{"s": "http://ex.org/0"}, {"s": "http://ex.org/1"}]
    assert result["row_count"] == 2
    assert result["truncated"] is True


def test_rows_within_cap_not_truncated():
    prepared = prepare_query("SELECT ?s WHERE { ?s ?p ?o }", 5)
    result = parse_response(_select_response(5), prepared, 50000)
    assert result["row_count"] == 5
    assert "truncated" not in result
