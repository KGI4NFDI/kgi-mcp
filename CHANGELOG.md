# Changelog

All notable changes to kgi-mcp are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

<!--
Category headings, in this order, only the ones that apply:
Added, Changed, Deprecated, Removed, Fixed, Security.

Collect changes under Unreleased. At release time rename it to the version and date,
e.g. "## [0.1.0] - 2027-01-15", and open a fresh Unreleased above it. The version also
lives in pyproject.toml and CITATION.cff.
-->

## [Unreleased]

### Added

- 0.1.0: first version.
- MCP tools `list_knowledge_graphs`, `get_knowledge_graph` and `run_sparql`.
- Typed output schemas for `list_knowledge_graphs` and `get_knowledge_graph`, listing
  every field of a knowledge graph record.
- Registry metadata loaded from the KGI4NFDI SPARQL endpoint, merged with the working
  SPARQL URLs and consortium names of kgi-interop-monitor.
- Read-only check for queries, automatic LIMIT, POST with GET fallback.
- SELECT results capped at max_rows rows, also when the query has a higher LIMIT.
- Bearer token access control for HTTP, tokens from a TOML file; open `/health`.
- Settings, including access control, from a config file and packaged defaults; unknown
  keys stop the server. No environment variables.
- Dockerfile and `compose.yaml` for running the HTTP server behind a reverse proxy.
- Demo notebook in `examples/demo_agent/` with a small agent loop for any model behind an
  OpenAI-compatible API; dependency group `demo`.
- stdio and stateless streamable HTTP transports.
