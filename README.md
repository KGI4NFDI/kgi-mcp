# kgi-mcp

[![Python](https://img.shields.io/badge/python-3.13%2B-blue.svg)](https://www.python.org/)
[![Coverage](https://img.shields.io/badge/coverage-89%25-green.svg)](CONTRIBUTING.md#checks)
[![License: MIT](https://img.shields.io/badge/code%20license-MIT-green.svg)](LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://black.readthedocs.io/)

An [MCP](https://modelcontextprotocol.io/) server that lets AI agents choose and query the
research knowledge graphs of the [KGI4NFDI](https://kgi.services.base4nfdi.de/) registry.

An agent gets the list of all registered graphs, picks the one that fits a question, reads
its details and sends read-only SPARQL queries to it. Queries go through this server only:
the agent names a graph by its registry ID, never a URL.

The server keeps no data of its own. At startup it loads the registry and the working
SPARQL URLs found by [kgi-interop-monitor](https://github.com/KGI4NFDI/kgi-interop-monitor)
and holds the merged list in memory. Restart it to refresh the data.

## Installation

From a clone of the repository:

```bash
uv sync
```

Or run it without a clone:

```bash
uvx --from "git+https://github.com/KGI4NFDI/kgi-mcp.git" kgi-mcp --transport http --port 8000
```

Python 3.13 or newer is required.

## Tools

| Tool | Purpose |
|---|---|
| `list_knowledge_graphs()` | All graphs with ID, title, description, consortium, website and whether a SPARQL endpoint is known |
| `get_knowledge_graph(kg_id)` | All details of one graph, including its SPARQL URL and ontologies |
| `run_sparql(kg_id, query, max_rows=50)` | Run a read-only query against that graph's endpoint |

`run_sparql` accepts SELECT, ASK, CONSTRUCT and DESCRIBE. Queries that rdflib cannot parse
(vendor syntax) are passed on unless they look like an update. A query without LIMIT gets
`LIMIT max_rows`, capped at `sparql.max_rows`. A SELECT never returns more than `max_rows`
rows, even if the query's own LIMIT is higher; cut results carry `"truncated": true`.
CONSTRUCT and DESCRIBE results are cut at `sparql.max_bytes` characters. An HTTP error from
the endpoint is returned as `{"error": ...}`, so the agent can fix its query.

The server instructions tell the agent to explore an unknown graph with small queries
first, since the server provides no schema information yet.

## Data sources

1. **Registry metadata** (required): the registry's SPARQL endpoint,
   `https://sparql.kgi.services.base4nfdi.de/api/`, queried with
   [`kgi_mcp/resources/registry.rq`](kgi_mcp/resources/registry.rq). If it cannot be loaded,
   the server does not start.
2. **Working SPARQL URLs** (optional): `knowledge_graphs.yaml` of kgi-interop-monitor. The
   registry often records a query web page instead of the SPARQL protocol URL; the monitor
   stores the URL that actually answers. It also supplies readable consortium names. If the
   file cannot be loaded, the server logs a warning and uses the registry's endpoint values.

Both are merged by registry ID (`KGR1`, `KGR7`, ...). A graph's SPARQL URL is the monitor's
`endpoint_url` if set, otherwise the registered endpoint if that is an HTTP(S) URL,
otherwise none.

## Configuration

Settings are resolved in this order, first match wins:

1. a TOML config file: `config.toml` in the working directory or the path given with
   `--config` (a given path that does not exist is an error)
2. the defaults in
   [`kgi_mcp/resources/config_defaults.toml`](kgi_mcp/resources/config_defaults.toml)

The command-line options `--transport`, `--host` and `--port` override both. Unknown keys in the
config file stop the server with a message. See [`config.toml.example`](config.toml.example)
for all settings. Source locations can be URLs or local file paths. The example sets
`transport = "http"`, the usual setup here. Without a config file the server defaults to stdio.

Access control is set in the `[auth]` section: `mode` is `token` (default) or `none`, and
`tokens_file` is the token file, `tokens.toml` by default. A relative `tokens_file` is
resolved against the folder of the config file, or the working directory without one. The
server reads no environment variables.

## Access control

Over HTTP every MCP request needs `Authorization: Bearer <token>`. `GET /health` is open.
Over stdio no token is needed.

Create the token file from the example and add one line per client:

```bash
cp tokens.toml.example tokens.toml
```

Generate random tokens:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Place tokens into the token file:

```toml
[tokens]
<the generated token> = "alice"
```

The server finds `tokens.toml` next to the config file, or in the working directory without
one; set `tokens_file` in `[auth]` for another location. The HTTP server refuses to start
without a usable token file unless `[auth]` has `mode = "none"`, which switches off access
control and is meant for local development only.

## Running

```bash
# start server (HTTP)
uv run kgi-mcp --transport http --host 0.0.0.0 --port 8000
# use settings from config file
uv run kgi-mcp --config path/to/config.toml
# local use (stdio)
uv run kgi-mcp --transport stdio
```

Inside the activated `.venv`, `kgi-mcp` works without `uv run`.

Over HTTP the MCP endpoint is `/mcp`. `GET /health` returns the number of loaded graphs, the
load time and whether the monitor file was available.

## Deployment with Docker

The image runs the HTTP server on port 8000 as an unprivileged user (UID 10001). It contains
no tokens and no instance configuration; both are mounted at runtime.

```bash
docker build -t kgi-mcp .
docker run -d --name kgi-mcp --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  -v "$PWD/tokens.toml:/config/tokens.toml:ro" \
  kgi-mcp
```

or with [`compose.yaml`](compose.yaml): `docker compose up -d --build`. `--build` rebuilds
the image, so a code change is picked up; without it, compose reuses the existing image.

Publishing the port on `127.0.0.1` only leaves HTTPS and the public host name to the reverse
proxy, which forwards to `http://127.0.0.1:8000`.

| Mount | Meaning |
|---|---|
| `/config/tokens.toml` | token file, required; must be readable by UID 10001, e.g. `sudo chown 10001 tokens.toml && chmod 400 tokens.toml` |
| `/config/config.toml` | optional config file, picked up automatically |

The container's working directory is `/config`, so the server finds both files there. Other
settings go in the mounted `config.toml`; transport, host and port are fixed by the
container's command.

Tokens are read at startup. After editing the token file, restart the container:
`docker restart kgi-mcp`. The registry is also loaded at startup, so a restart refreshes it
too. Docker reports the container as healthy once `/health` answers.

```bash
docker stop kgi-mcp     # stop; stays stopped across reboots despite the restart policy
docker start kgi-mcp    # start again with the same port and mounts
docker rm kgi-mcp       # remove, e.g. to run it again with other options
docker logs -f kgi-mcp  # follow the server log
```

With compose, run `docker compose stop`, `docker compose down` (stop and remove) or
`docker compose logs -f` in the folder with `compose.yaml`.

## Connecting a client

Any MCP client that supports Streamable HTTP and custom headers can connect:

- URL: `https://<your-host>/mcp`
- Header: `Authorization: Bearer <token>` (not needed if the server runs with
  `mode = "none"` in `[auth]`)

To try the tools without an AI client, use the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

Add the server with transport "Streamable HTTP", the URL above and the
`Authorization` header, then connect and call the tools from the Tools tab.
Requires Node.js.

## Demo notebook

[`examples/demo_agent/demo_agent.ipynb`](examples/demo_agent/demo_agent.ipynb) is a Jupyter
notebook that uses the server like any MCP client: it lists the tools, runs SPARQL queries and
lets a language model choose and query knowledge graphs. It works with any model behind an
OpenAI-compatible API. Setup and configuration are explained in the notebook.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). `make audit` runs formatting, lint and tests with coverage.

There is deliberately no `AGENTS.md`: recent studies found that such context files tend to lower
the success rate of coding agents and raise their cost.

## License

Source code: MIT. Documentation: CC-BY-4.0. Configuration and trivial files: CC0-1.0.
See [LICENSING.md](LICENSING.md).
