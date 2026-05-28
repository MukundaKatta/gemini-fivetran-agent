"""ADK Gemini 2.5 Flash agent that triages Fivetran connector health.

Two modes (toggled by env var GEMINI_FIVETRAN_STUB):
- "1" (default): the four tools return hand-written fixtures from
  `stubs.py`. Lets reviewers reproduce the demo with zero Fivetran setup.
- "0": the agent is wired to the live Fivetran MCP server over stdio,
  read-only, via an ADK McpToolset.

Either way the agent's job is identical: read connector status, sync
state, and recent error events, then report connector health with
verbatim evidence.
"""

from __future__ import annotations

from typing import Any

from gemini_fivetran_agent.prompt import SYSTEM_PROMPT
from gemini_fivetran_agent.tools import build_tools


try:
    from google.adk.agents import LlmAgent
    _ADK_AVAILABLE = True
except ImportError:  # pragma: no cover
    _ADK_AVAILABLE = False


AGENT_NAME = "gemini_fivetran_agent"


def build_agent(model: str = "gemini-2.5-flash") -> Any:
    """Build the ADK LlmAgent with the Fivetran health tools attached."""
    if not _ADK_AVAILABLE:
        return None
    return LlmAgent(
        model=model,
        name=AGENT_NAME,
        instruction=SYSTEM_PROMPT,
        tools=build_tools(),
    )
