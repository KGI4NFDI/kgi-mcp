# Contributing to kgi-mcp

## Getting set up

```bash
uv sync
cp config.toml.example config.toml   # optional
cp tokens.toml.example tokens.toml   # only for the HTTP transport
```

**Never commit `.env`, `config.toml` or `tokens.toml`.** They are listed in `.gitignore`.
For local tests without tokens, set `mode = "none"` in the `[auth]` section of your
`config.toml`.

## Checks

```bash
make test                   # pytest
make formatting             # isort and black, rewriting files
make check-formatting       # isort and black, check only
make check-code             # flake8
make check-coverage         # pytest with coverage
make check-coverage-report  # same, plus missing lines and an HTML report in htmlcov/
make coverage-badge         # check-coverage, then update the coverage badge in the README
make audit                  # check-formatting + check-code + coverage-badge
```

`make audit` must pass before a change is merged. The
[Audit workflow](.github/workflows/audit.yml) runs it on GitHub for every push and pull
request, on Python 3.13 and 3.14, and also checks the coverage badge and the package build.

`make audit` runs `coverage-badge` last, which rewrites the percentage and its colour in the
README from the coverage run that just happened. If that leaves the README modified, commit
it along with your change. The tests need no network: `pytest-httpserver` stands in for the
registry, the monitor file and graph endpoints.

The demo notebook in `examples/demo_agent/` has its own dependency group
(`uv sync --group demo`) and is not part of the checks. Commit it without outputs: run
`uv run nbstripout --install` once to strip them on every commit, or strip them by hand with
`uv run nbstripout examples/demo_agent/demo_agent.ipynb`.

## Code style

- black, line length 99; isort with the black profile; flake8 with max line length 120 and
  E203 ignored.
- Every Python file starts with the SPDX header and a one-sentence module docstring:

  ```python
  # SPDX-FileCopyrightText: 2026 ZB MED – Information Centre for Life Sciences
  # SPDX-FileContributor: Your Name
  # SPDX-License-Identifier: MIT

  """Load the registry metadata from its SPARQL endpoint."""
  ```

  There is one `SPDX-FileContributor` line per person. When you make a substantial change to
  an existing file, add your name in a new line below the existing ones:

  ```python
  # SPDX-FileContributor: Jane Doe
  # SPDX-FileContributor: Your Name
  ```

  For the notebook, the header is in `demo_agent.ipynb.license` next to it.

- Google-style docstrings for public classes and functions, kept short: one summary line,
  a few words per Args, Returns and Raises entry.
- Comment only the non-obvious why. No Markdown in comments or docstrings.
- One logger per module: `logger = logging.getLogger(__name__)`.
- Project files are TOML, read with `tomllib`. YAML is read only for the monitor file.
- Data files the package reads, such as queries and default settings, go into
  `kgi_mcp/resources/` and are read with `importlib.resources`, so that they are also found
  in an installed package.

## Tests

Tests live in `tests/`, mirror the package and are named `*_test.py`. Test data sits next to
the test that uses it. New behaviour needs a test; a bug fix needs a test that fails
without the fix.

## Adding a data source

Add a module named after the source, e.g. `kgi_mcp/registry.py`, with a `load_...()`
function that reads it through `fetch_text()` and raises `LoadError` on failure. Merge its
result in `kgi_mcp/catalog.py` and add any new field to `KnowledgeGraph`. Agree the plan
before building it.

## Commits and pull requests

Imperative mood, short, about why rather than what. One topic per branch. Mention changes
to tools, settings or the token file format in the pull request.
