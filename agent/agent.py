"""Gemini agent that answers data-pipeline-health questions grounded in Fivetran via MCP.

Architecture:
  - Gemini 2.0 Flash on Vertex AI is the planner / responder.
  - Fivetran MCP server (official, github.com/fivetran/fivetran-mcp) exposes
    list-connections / get-connection / list-destinations / get-group tools
    against the user's Fivetran account.
  - agent-safety MCP server provides validate_args + check_egress + diff_snapshot
    so the agent's Fivetran calls are sanity-checked before they hit the API.

Run locally with `adk web` in the project root.
Deploy with `adk deploy cloud_run --with_ui`.
"""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import Agent
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import (
    StdioConnectionParams,
    StreamableHTTPConnectionParams,
)
from mcp import StdioServerParameters


def _fivetran_toolset() -> McpToolset:
    """Spawn the official Fivetran MCP server via `uvx` as a stdio subprocess."""
    api_key = os.environ.get("FIVETRAN_API_KEY")
    api_secret = os.environ.get("FIVETRAN_API_SECRET")
    if not api_key or not api_secret:
        raise RuntimeError(
            "FIVETRAN_API_KEY and FIVETRAN_API_SECRET are required. "
            "Generate a system key at https://fivetran.com/account/settings/users."
        )
    # FIVETRAN_ALLOW_WRITES stays unset (defaults to "false"): the agent is
    # strictly read-only, so even if the model tries to call a mutating tool the
    # server will refuse.
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command="uvx",
                args=[
                    "--from",
                    "git+https://github.com/fivetran/fivetran-mcp",
                    "fivetran-mcp",
                ],
                env={
                    "FIVETRAN_API_KEY": api_key,
                    "FIVETRAN_API_SECRET": api_secret,
                    "FIVETRAN_ALLOW_WRITES": "false",
                },
            ),
            timeout=45,
        ),
    )


def _safety_toolset() -> McpToolset | None:
    """Optionally attach the agent-safety-mcp HTTP endpoint for guardrails."""
    url = os.environ.get("AGENT_SAFETY_MCP_URL")
    if not url:
        return None
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(url=url),
    )


SYSTEM_PROMPT = """\
You are a data-pipeline oncall agent. Your data source is the user's
Fivetran account, accessed read-only through MCP tools.

Rules:
1. Before answering, query Fivetran. Never invent a connector id, sync time,
   destination, or schema.
2. Cite the connector id and the most recent sync timestamp for every claim.
3. If a question asks about brokenness or freshness, base it on the last
   successful sync timestamp and the most recent failure record.
4. When asked to rank or prioritize, surface at most three connectors.
5. When proposing a fix, name a concrete next action (re-run, check source
   credentials, contact data owner) tied to the failure evidence.
6. Keep replies short. No filler, no apologies, no restating the question.

When you build a non-trivial query and the agent-safety tools are available,
run validate_args on the call before sending it to Fivetran.\
"""


def _build_root_agent() -> Agent:
    tools: list[Any] = [_fivetran_toolset()]
    safety = _safety_toolset()
    if safety is not None:
        tools.append(safety)
    return Agent(
        model=os.environ.get("GEMINI_MODEL", "gemini-2.0-flash-001"),
        name="data_pipeline_agent",
        instruction=SYSTEM_PROMPT,
        tools=tools,
    )


def __getattr__(name: str) -> Any:
    """Lazy module attribute access.

    `root_agent` is built on first access, not at import time. That keeps imports
    cheap (and testable) without requiring live Fivetran credentials just to
    inspect the module. ADK's loader reads `agent.root_agent`, which triggers
    this hook the first time it's referenced.
    """
    if name == "root_agent":
        value = _build_root_agent()
        globals()["root_agent"] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
