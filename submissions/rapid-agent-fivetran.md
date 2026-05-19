# Google Cloud Rapid Agent — Fivetran Track submission

**Project name**: gemini-fivetran-agent

**Tagline**: A Gemini 2.0 Flash agent that answers data-pipeline-health questions through the official Fivetran MCP server, ranking broken connectors and grounding every claim in real sync history.

**Track**: Fivetran

## What it does

The agent is a data-pipeline oncall assistant. Every question is answered from real Fivetran records, not invention. The agent picks the right MCP tools (list-connections / get-connection / list-destinations / get-group) and Gemini renders the final answer with connector-id and sync-timestamp citations.

A second, optional MCP layer (`agent-safety-mcp`) is attached over Streamable HTTP. When configured, every call the agent emits can be validated and policy-checked before it reaches the Fivetran API.

## How it uses Google Cloud + Fivetran

- **Vertex AI**: Gemini 2.0 Flash is the planner / responder. `GOOGLE_GENAI_USE_VERTEXAI=TRUE` routes through Vertex.
- **Google Cloud Agent Builder (ADK)**: the agent is wired with `google.adk.agents.Agent` + `McpToolset` + `StdioConnectionParams`. `adk deploy cloud_run --with_ui` produces a hosted chat URL judges can open and try.
- **Fivetran**: live data movement platform. The agent connects through the official `fivetran-mcp` server. `FIVETRAN_ALLOW_WRITES=false` is enforced so the demo cannot trigger syncs or modify connectors — strictly read.
- **Fivetran MCP tools**: 100+ tools spanning connections, destinations, groups, metadata, webhooks. The agent only needs the read-side.

## Why Fivetran

Fivetran is the backbone of a huge slice of analytics pipelines. When a connector breaks, the blast radius covers downstream warehouses, dashboards, and ML features. The official MCP server exposes the exact connector/sync primitives an oncall engineer needs — and adding Gemini reasoning gives that oncall context across the whole account, not just one connector at a time.

## What the agent will be asked

In the 3-min demo video:

1. "Which of my connectors haven't synced successfully in 24 hours?"
2. "For the broken `postgres_prod` connector, what's the failure pattern over the last week?"
3. "Rank my connections by risk-of-breaking in the next 24 hours. Cite each connector id."

The judge sees Gemini decide between Fivetran MCP tools, run real read calls against the account, and ground every recommendation in returned connector records.

## Stack

- Google Cloud: **Vertex AI** (Gemini 2.0 Flash) + **Cloud Run** (hosted via `adk deploy cloud_run`)
- Fivetran: **Fivetran account** + **Fivetran MCP Server** (official, https://github.com/fivetran/fivetran-mcp)
- Python 3.12, google-adk 1.33, mcp 1.x, uv (for `uvx`)
- Optional second MCP: agent-safety-mcp (validate_args / check_egress / diff_snapshot)

## Links

- Repo: https://github.com/MukundaKatta/gemini-fivetran-agent
- Hosted demo URL: *<filled after Cloud Run deploy>*
- 3-min demo video: *<filled when recorded>*

## Originality

This project was newly created during the contest period. It does not modify any earlier project. It uses the official Fivetran MCP server as a third-party dependency, and optionally the author's `agent-safety-mcp` HTTP service, also created within the contest period. No code from earlier projects is forked or embedded; both MCP services are accessed only via their public protocol interfaces.
