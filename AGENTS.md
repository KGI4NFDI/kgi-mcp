# AGENTS.md

Guide for coding agents working on this repository.

## Purpose

kgi-mcp is an MCP server for the knowledge graphs of the KGI4NFDI registry. It loads the
registry and the monitor file of kgi-interop-monitor once at startup and offers three
read-only tools: `list_knowledge_graphs`, `get_knowledge_graph`, `run_sparql`. Queries are
sent only to the SPARQL URL of a registered graph, never to a URL from the agent.

## Layout

- `kgi_mcp/cli.py`: `serve` subcommand
- `kgi_mcp/config.py`: config file, then `config_defaults.toml`; access settings from the
  environment
- `kgi_mcp/fetch.py`: read a URL or a local file, `LoadError`
- `kgi_mcp/registry.py`: load the registry with `registry_query.rq`
- `kgi_mcp/monitor.py`: load `knowledge_graphs.yaml` of kgi-interop-monitor
- `kgi_mcp/catalog.py`: `KnowledgeGraph` record, merge rules, `load_catalog()`
- `kgi_mcp/sparql.py`: read-only check, LIMIT, row cap, sending queries
- `kgi_mcp/auth.py`: bearer tokens from the TOML token file
- `kgi_mcp/server.py`: FastMCP instance, tools, `/health`
- `tests/`: mirrors the package, `*_test.py`, test data next to the tests
- `examples/demo_agent/`: demo notebook; talks to the server only over MCP, imports nothing
  from `kgi_mcp`, committed without outputs, not part of `make audit`

## Checks

Run `make audit` (black check, flake8, pytest with coverage) before you finish. It updates
the coverage badge in README.md as its last step; leave that change in place.
`make formatting` fixes formatting. Tests must not need network access.

## Rules

- **Agree a plan with the user before building new features.**
- Never commit `.env`, `config.toml` or `tokens.toml`. Never log tokens.
- Check the API of the installed fastmcp version before using it; do not write it from memory.
- Every Python file starts with the SPDX header (see CONTRIBUTING.md) and a module
  docstring of one sentence, at most two.

## Comments and docstrings

Write them the way an experienced developer writes them by hand:

- Short. Function docstrings: one summary line; Args, Returns, Raises with a few words per
  entry. No paragraphs of background.
- Only where needed. Comment the non-obvious why. Do not comment what the code plainly
  does or restate a function's name.
- No Markdown in comments or docstrings: no backticks, bold or bullet lists.
- No "Note:", "Important:", "This ensures that ...", "We ...", no emojis, no decorative
  section banners, no comments describing changes ("now uses ..."), no TODOs without a reason.

The same applies to commit messages, the README and other project files: concise, no filler.
