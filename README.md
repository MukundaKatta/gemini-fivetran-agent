# gemini-fivetran-agent

A data-pipeline reliability agent built on **Google Cloud Agent Builder
(ADK)**, **Vertex AI Gemini 2.5 Flash**, and the **Fivetran MCP server**.

You name a connector ("why did postgres_prod fail?"). The agent reads the
connector's status, its sync state, its last/next sync, and its recent
error events, then returns a connector **health report** with
byte-for-byte evidence: the exact `sync_state`, the exact error message
and code, the exact schema name, and the exact timestamps. No
paraphrasing.

Built for the Google Cloud Rapid Agent Hackathon, Fivetran partner track.
Deadline: 2026-06-11.

## What it does

The agent uses four read-only operations the Fivetran MCP server exposes:

1. `list_connectors()` lists every connector with its
   `status.sync_state`.
2. `get_connector(connector_id)` reads the service, schema,
   sync_frequency, succeeded_at, failed_at, and failure_reason.
3. `get_connector_sync_status(connector_id)` reads the last completed
   sync and the next scheduled sync.
4. `list_connector_errors(connector_id)` reads the most recent error
   events (each has a `code`, a `message`, and a `timestamp`).

The answer is five labeled sections: **STATUS**, **DIAGNOSIS**,
**IMPACT**, **REMEDIATION**, **NEXT STEP**. Every sync state, error
message, code, schema name, and timestamp is byte-for-byte from a tool
result. STATUS is **BROKEN** when `sync_state` is `error`, **DELAYED**
when it is `rescheduled`, **PAUSED** when the connector is paused, and
**HEALTHY** otherwise; an unknown connector id is reported as
**UNKNOWN** with no invented diagnosis. The agent is read-only: it
diagnoses, it never triggers a sync or rotates a credential.

## Demo scenario

Ask: `Why did the postgres_prod connector fail?`

The agent:
1. Lists three connectors (`postgres_prod`, `salesforce_crm`,
   `stripe_billing`).
2. Reads `postgres_prod`: `sync_state: error`, schema `public_prod`,
   last `succeeded_at: 2026-05-27T06:02:10Z`.
3. Reads its sync status: next sync `2026-05-28T12:14:22Z`.
4. Reads its errors: most recent is `sync_failure` -
   `FATAL: password authentication failed for user "fivetran"` at
   `2026-05-28T06:14:22Z`, preceded by `connection_test_failure`.
5. Returns **STATUS: BROKEN postgres_prod** with the failing sync state,
   the verbatim auth error, the stale `public_prod` schema, and the
   timestamps all quoted exactly, plus a read-only remediation.

**Live demo:** https://gemini-fivetran-agent-1030412920700.us-central1.run.app
(stub mode, no credentials needed).

## Quickstart (stub mode, zero cloud setup)

```sh
python -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Run the deterministic smoke (no LLM call, no Fivetran creds needed)
.venv/bin/python smoke.py

# Run the test suite (pytest)
.venv/bin/pytest -q
```

The core triage tests are plain `unittest.TestCase` classes with **no
third-party dependencies**, so you can also run them against a bare
interpreter without installing anything:

```sh
PYTHONPATH=src GEMINI_FIVETRAN_STUB=1 python -m unittest discover -s tests
```

(pytest collects the same `unittest.TestCase` classes, so both runners
exercise the identical suite.)

Stub mode is the default. The four tools return hand-written fixtures
shaped exactly like the Fivetran MCP server's responses, so agent
behavior is identical between stub and real mode.

### Programmatic API (stub mode, no cloud)

`ask(question, use_llm=False)` runs the deterministic tool chain and
returns an `AgentResponse` with the rendered 5-section report in
`final_text` — no Vertex AI, no Fivetran credentials:

```python
from gemini_fivetran_agent.runner import ask

resp = ask("Why did the postgres_prod connector fail?")  # use_llm=False default
print(resp.final_text)
# STATUS: BROKEN postgres_prod - sync_state "error"
# DIAGNOSIS: The most recent error event is sync_failure: "FATAL: ..." ...
# IMPACT: ...
# REMEDIATION: ...
# NEXT STEP: ...
```

The package ships a `py.typed` marker, so type checkers (mypy, pyright)
pick up its inline annotations when it is installed as a dependency.

## Real mode (live Fivetran MCP server + Vertex AI Gemini)

In real mode the agent is wired to the live Fivetran MCP server over
stdio via an ADK `McpToolset`. Set:

```sh
# Switch off stub mode -> the agent uses the Fivetran MCP server
export GEMINI_FIVETRAN_STUB=0

# Fivetran (the MCP server reads these)
export FIVETRAN_API_KEY="<api-key>"
export FIVETRAN_API_SECRET="<api-secret>"

# How ADK launches the server. Fivetran's MCP server is clone-and-run,
# so point this at your local entrypoint (default: fivetran-mcp).
export FIVETRAN_MCP_COMMAND="fivetran-mcp"

# Vertex AI Gemini
export GOOGLE_CLOUD_PROJECT="my-gcp-project"
export GOOGLE_CLOUD_LOCATION="us-central1"
export GOOGLE_GENAI_USE_VERTEXAI=true
```

The agent only ever calls the read-only connector operations, so it can
diagnose health but never change Fivetran. Then:

```python
from gemini_fivetran_agent.runner import ask
print(ask("Why did the postgres_prod connector fail?", use_llm=True).final_text)
```

## Environment variables

| Variable                    | Purpose                                    | Default |
| --------------------------- | ------------------------------------------ | ------- |
| `GEMINI_FIVETRAN_STUB`      | `1` = fixtures, `0` = live Fivetran MCP    | `1`     |
| `FIVETRAN_API_KEY`          | Fivetran API key (real mode only)          | unset   |
| `FIVETRAN_API_SECRET`       | Fivetran API secret (real mode only)       | unset   |
| `FIVETRAN_MCP_COMMAND`      | Command ADK uses to launch the MCP server  | `fivetran-mcp` |
| `GOOGLE_CLOUD_PROJECT`      | Vertex AI project (LLM path only)          | unset   |
| `GOOGLE_CLOUD_LOCATION`     | Vertex AI region                           | unset   |
| `GOOGLE_GENAI_USE_VERTEXAI` | `true` to use Vertex AI Gemini             | unset   |

## Output contract

Five sections, in order, from `src/gemini_fivetran_agent/prompt.py`.

- **STATUS**: `BROKEN` / `DELAYED` / `PAUSED` / `HEALTHY` / `UNKNOWN` +
  the connector id and its verbatim `sync_state`.
- **DIAGNOSIS**: the root cause, quoting the most recent error message
  and code plus the timestamp.
- **IMPACT**: which schema is stale and since when, quoting the schema
  name and the last `succeeded_at`.
- **REMEDIATION**: the concrete fix, stating plainly that the agent is
  read-only.
- **NEXT STEP**: one signal to watch that confirms recovery.

## Repo layout

```
src/gemini_fivetran_agent/
  __init__.py
  agent.py     # build_agent() -> ADK LlmAgent with Fivetran tools
  prompt.py    # 5-section system prompt (STATUS/DIAGNOSIS/IMPACT/...)
  runner.py    # ask() with use_llm toggle for tests vs Vertex AI
  stubs.py     # fixtures shaped like the Fivetran MCP server
  tools.py     # 4 tools + real-mode McpToolset wiring

tests/
  conftest.py
  test_tools.py            # the four tools, Fivetran-MCP-shaped fields
  test_agent.py            # end-to-end triage contract (verbatim evidence)
  test_runner_internals.py # renderer branches: PAUSED/healthy/extraction

smoke.py        # end-to-end stub-mode smoke test
main.py         # FastAPI entry for Cloud Run
Procfile
pyproject.toml
LICENSE         # MIT
```

## License

MIT, see `LICENSE`.
