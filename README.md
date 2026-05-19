# gemini-fivetran-agent

A Gemini 2.0 Flash agent on Vertex AI that answers data-pipeline health questions grounded in **Fivetran** via the official **Fivetran MCP server**, with an optional **agent-safety-mcp** guardrail layer.

Built for the Google Cloud Rapid Agent Hackathon — Fivetran track.

## Architecture

```
+--------------+          +---------------------+
|   Browser    |  chat    |  ADK web UI on      |
|  (judge)     +--------->|  Cloud Run          |
+--------------+          +----------+----------+
                                     |
                                     | function-calling loop
                                     v
                          +----------+----------+
                          |  Gemini 2.0 Flash   |
                          |  on Vertex AI       |
                          +----------+----------+
                                     |
                  MCP stdio          |        MCP streamable-http
        +------------------+         |         +-----------------------+
        | Fivetran MCP     |<--------+-------->| agent-safety-mcp      |
        | (writes off)     |                   | (optional guardrails) |
        +--------+---------+                   +-----------------------+
                 |
                 | Fivetran REST API (system key)
                 v
        +--------+---------+
        | Fivetran         |
        | connectors       |
        +------------------+
```

- **Read-only** Fivetran access (`FIVETRAN_ALLOW_WRITES=false`) so the demo cannot mutate connectors.
- **Oncall-shaped**: the system prompt forces the agent to cite the last successful sync timestamp on every claim.
- **Safety layer**: validate_args / check_egress / diff_snapshot live in a separate MCP service for layered defense.

## Local dev

Requires Python 3.11+ and `uv` (for `uvx fivetran-mcp`). Install uv with `curl -LsSf https://astral.sh/uv/install.sh | sh`.

```bash
pip install -e .
export FIVETRAN_API_KEY='...'
export FIVETRAN_API_SECRET='...'
export GOOGLE_GENAI_USE_VERTEXAI=TRUE
export GOOGLE_CLOUD_PROJECT=<your-project>
export GOOGLE_CLOUD_LOCATION=us-central1
# Optional: layer on the safety guardrails
export AGENT_SAFETY_MCP_URL=https://agent-safety-mcp-444075785245.us-central1.run.app/mcp

adk web .
```

Then open http://localhost:8000.

## Deploy to Cloud Run

```bash
adk deploy cloud_run --project="$GOOGLE_CLOUD_PROJECT" \
  --region=us-central1 --service_name=fivetran-agent \
  --with_ui --allow_origins='*' .
```

Set the following on the Cloud Run service:
- `GOOGLE_GENAI_USE_VERTEXAI=TRUE`
- `GOOGLE_CLOUD_PROJECT`
- `GOOGLE_CLOUD_LOCATION`
- `FIVETRAN_API_KEY`
- `FIVETRAN_API_SECRET`
- `AGENT_SAFETY_MCP_URL` (optional)

## What to ask it

Once deployed against a Fivetran account with live connectors:

- "Which of my connectors haven't synced successfully in 24 hours?"
- "For the broken `postgres_prod` connector, what's the failure pattern over the last week?"
- "Rank my connections by risk-of-breaking next 24h. Cite each connector id."

The agent calls `list-connections` / `get-connection` / `list-destinations` MCP tools and grounds every claim in real Fivetran records.

## Why this isn't an extension of pre-existing work

The Rapid Agent rules require projects to be newly created during the contest period, not modifications or extensions of earlier work. The agent in this repo is brand new: every Python file in `agent/` was written from scratch during the contest window, and the git history starts inside that window. The two MCP servers it talks to (`fivetran-mcp`, published by Fivetran on GitHub, and `agent-safety-mcp`) are consumed strictly over their public MCP protocol interface. There is no fork, no vendored copy, and no source-level modification of either. They are runtime dependencies, in the same sense a Cloud Run service depends on Vertex AI. The novel contribution is the agent itself: the prompt, the tool wiring, the Cloud Run packaging, and the safety-layer composition.

## License

Apache 2.0
