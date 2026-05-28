"""The four agent tools: list_connectors, get_connector,
get_connector_sync_status, list_connector_errors.

These are the read-only operations the Fivetran MCP server exposes. In
stub mode (GEMINI_FIVETRAN_STUB=1, the default) the four callables return
hand-written fixtures from `stubs.py` so reviewers can reproduce the demo
with zero Fivetran credentials. In real mode (GEMINI_FIVETRAN_STUB=0)
`build_tools()` hands the agent an ADK McpToolset wired to the live
Fivetran MCP server, so the LLM drives the exact same operations against
a real Fivetran account.

The four functions are plain callables (they work without ADK, for unit
tests and the deterministic runner). `build_tools()` wraps them for the
agent.
"""

from __future__ import annotations

import os
import shlex
from typing import Any

from gemini_fivetran_agent import stubs


def _is_stub() -> bool:
    return os.environ.get("GEMINI_FIVETRAN_STUB", "1") == "1"


# ---------------------------------------------------------------------------
# Tool 1: list_connectors
# ---------------------------------------------------------------------------


def list_connectors() -> dict[str, Any]:
    """List every connector on the Fivetran account.

    Returns: {"connectors": [{"id", "service", "schema", "paused",
    "status": {"setup_state", "sync_state", "update_state"}}, ...]}
    """
    return {"connectors": stubs.stub_list_connectors()}


# ---------------------------------------------------------------------------
# Tool 2: get_connector
# ---------------------------------------------------------------------------


def get_connector(connector_id: str = "") -> dict[str, Any]:
    """Fetch one connector's full detail.

    Returns the connector with `found: True` and fields service, schema,
    sync_frequency, status, succeeded_at, failed_at, and failure_reason;
    or `found: False` when the connector id is unknown.
    """
    return stubs.stub_get_connector(connector_id)


# ---------------------------------------------------------------------------
# Tool 3: get_connector_sync_status
# ---------------------------------------------------------------------------


def get_connector_sync_status(connector_id: str = "") -> dict[str, Any]:
    """Read a connector's last completed sync and next scheduled sync.

    Returns: {"id", "found", "sync_state", "last_sync_completed_at",
    "next_sync_at", "is_historical_sync", "failure_reason"}.
    """
    return stubs.stub_get_connector_sync_status(connector_id)


# ---------------------------------------------------------------------------
# Tool 4: list_connector_errors
# ---------------------------------------------------------------------------


def list_connector_errors(connector_id: str = "") -> dict[str, Any]:
    """List the most recent error events for a connector (newest first).

    Returns: {"id", "found", "errors": [{"code","message","timestamp"},
    ...]} with `found: False` when the connector id is unknown.
    """
    return stubs.stub_list_connector_errors(connector_id)


# ---------------------------------------------------------------------------
# ADK tool wiring
# ---------------------------------------------------------------------------


def _build_fivetran_mcp_toolset() -> Any:
    """Real mode: connect ADK to the Fivetran MCP server over stdio,
    read-only. The LLM then drives the same list / get / sync-status /
    errors operations that the stub callables emulate.

    Fivetran's MCP server (`fivetran/fivetran-mcp`) is clone-and-run
    rather than a published npx package, so the launch command is taken
    from FIVETRAN_MCP_COMMAND (default: `fivetran-mcp`). Fivetran API
    credentials are read from the environment by the server itself. The
    toolset is only built in real mode, so tests and the offline demo
    never reach this code.
    """
    from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
    from mcp import StdioServerParameters

    raw = os.environ.get("FIVETRAN_MCP_COMMAND", "fivetran-mcp")
    argv = shlex.split(raw)
    command, args = argv[0], argv[1:]

    server = StdioServerParameters(
        command=command,
        args=args,
        env={
            "FIVETRAN_API_KEY": os.environ.get("FIVETRAN_API_KEY", ""),
            "FIVETRAN_API_SECRET": os.environ.get("FIVETRAN_API_SECRET", ""),
        },
    )
    return McpToolset(connection_params=StdioConnectionParams(server_params=server))


def build_tools() -> list[Any]:
    """Build the agent's tools.

    Stub mode (default): four ADK FunctionTools over the local callables,
    so the demo runs with zero Fivetran credentials. Real mode: a single
    ADK McpToolset bound to the live Fivetran MCP server.
    """
    if not _is_stub():
        return [_build_fivetran_mcp_toolset()]
    from google.adk.tools import FunctionTool

    return [
        FunctionTool(func=list_connectors),
        FunctionTool(func=get_connector),
        FunctionTool(func=get_connector_sync_status),
        FunctionTool(func=list_connector_errors),
    ]
