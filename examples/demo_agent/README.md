# kgi-mcp demo notebook

`demo_agent.ipynb` shows how an agent uses the kgi-mcp server:

- connect to the server and list its tools,
- call the tools directly, without a model,
- run simple SPARQL queries through `run_sparql`,
- let a language model choose knowledge graphs for questions in natural language,
- follow one question from the choice of a graph to a SPARQL result, with a trace of every
  tool call.

The notebook talks to the server only over MCP and imports nothing from `kgi_mcp`.

## Prerequisites

- A running kgi-mcp server with HTTP transport, started from the repository root:
  `uv run python -m kgi_mcp serve --transport http --port 8000`
- A token for that server (see "Access control" in the [main README](../../README.md)).
- A model behind an OpenAI-compatible Chat Completions API that supports tool calling:
  a self-hosted model (e.g. vLLM), OpenAI or Claude.

## Setup

```bash
uv sync --group demo
uv run nbstripout --install   # needs a git repository; strips outputs on commit
```

Put the connection details in a `.env` file next to the notebook. It is ignored by git.

```bash
cp examples/demo_agent/.env.example examples/demo_agent/.env
```

| Variable | Meaning |
|---|---|
| `KGI_MCP_URL` | MCP endpoint of the server, default `http://localhost:8000/mcp` |
| `KGI_MCP_TOKEN` | token for the kgi-mcp server |
| `LLM_BASE_URL` | base URL of the model API, overrides the preset |
| `LLM_MODEL` | model name, overrides the preset |
| `LLM_API_KEY` | API key for the model |

The configuration cell loads this file with python-dotenv, so it works in JupyterLab,
PyCharm and other frontends alike. Variables already set in the environment take precedence.
An empty or missing token or key is asked for when the notebook runs; keys and tokens are
never stored in the notebook. The file is separate from the server's `.env` in the
repository root, which the notebook never reads.

In the first code cell, `PRESET` selects `local`, `openai` or `claude`; it sets the base URL
and a default model, and the variables above override it. `DEMO_KG` is the graph used for
the SPARQL examples (default `KGR7`, the Culture Knowledge Graph).

## Start

```bash
uv run jupyter lab examples/demo_agent/demo_agent.ipynb
```

In PyCharm, open the notebook and choose the project's `.venv` as interpreter. A later
`uv sync` without `--group demo` removes the demo packages from it again. After changing
`.env`, restart the kernel: values that are already loaded are not replaced.

Commit the notebook without outputs. Without the git filter, strip them by hand:
`uv run nbstripout examples/demo_agent/demo_agent.ipynb`.

## Notes on models

- Claude's [OpenAI compatibility layer](https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk)
  is meant for testing and comparing models, not for production use.
- A self-hosted model must support tool calling, and the server must have it enabled. For
  vLLM: `--enable-auto-tool-choice` and a `--tool-call-parser` that matches the model; some
  models also need `--chat-template`. See the
  [vLLM tool calling docs](https://docs.vllm.ai/en/latest/features/tool_calling.html).
- For the newest OpenAI models, tool calling requires the Responses API, which this notebook
  does not use. The `openai` preset therefore uses `gpt-6.1-terra`.
