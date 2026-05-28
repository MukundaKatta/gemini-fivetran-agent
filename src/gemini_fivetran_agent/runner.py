"""Programmatic runner for the gemini-fivetran-agent.

Two paths:
- `ask(question, use_llm=True)`: full ADK Runner against Vertex AI
  Gemini 2.5 Flash. Requires GOOGLE_CLOUD_PROJECT and
  GOOGLE_GENAI_USE_VERTEXAI=true in the environment.
- `ask(question, use_llm=False)` (default for tests/smoke): a
  deterministic local tool-chain that walks list_connectors ->
  get_connector -> get_connector_sync_status -> list_connector_errors
  and renders the same 5-section health report the LLM would produce.
  Runs with zero Fivetran credentials and gives tests a stable assertion
  target.
"""

from __future__ import annotations

import asyncio
import os
import re
from dataclasses import dataclass, field
from typing import Any

from gemini_fivetran_agent.agent import AGENT_NAME, build_agent
from gemini_fivetran_agent import tools as agent_tools


try:
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    _ADK_RUNNER_AVAILABLE = True
except ImportError:  # pragma: no cover
    _ADK_RUNNER_AVAILABLE = False


@dataclass
class AgentResponse:
    final_text: str
    events: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None


# A connector id looks like "postgres_prod" / "salesforce_crm": a lowercase
# token containing at least one underscore.
_TOKEN_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")


def _extract_connector_id(question: str, known_ids: list[str]) -> tuple[str | None, bool]:
    """Return (connector_id, found).

    - A known connector id mentioned in the question -> (id, True).
    - An unknown connector-shaped token -> (token, False) so the caller
      can report "not found" instead of inventing a diagnosis.
    - Nothing connector-shaped -> (None, False) -> fleet summary.
    """
    q = (question or "").lower()
    for cid in known_ids:
        if cid in q:
            return cid, True
    m = _TOKEN_RE.search(q)
    if m:
        return m.group(0), False
    return None, False


def _health(connector: dict[str, Any]) -> str:
    """Classify a connector into BROKEN / DELAYED / PAUSED / HEALTHY from
    its paused flag and `status.sync_state`."""
    if connector.get("paused"):
        return "PAUSED"
    state = (connector.get("status") or {}).get("sync_state", "")
    if state == "error":
        return "BROKEN"
    if state in ("rescheduled", "delayed"):
        return "DELAYED"
    return "HEALTHY"


# ---------------------------------------------------------------------------
# Deterministic local chain (no LLM). Also used as the no-LLM smoke path.
# ---------------------------------------------------------------------------


def _render_not_found(connector_id: str, known_ids: list[str]) -> str:
    known = ", ".join(known_ids)
    return (
        f"STATUS: UNKNOWN {connector_id} - not found in this Fivetran account.\n"
        f'DIAGNOSIS: list_connectors returned {known}; "{connector_id}" is not '
        "among them, so there is no status, error, or sync history to read.\n"
        "IMPACT: Not assessed; the connector does not exist on this account.\n"
        "REMEDIATION: Check the connector id and re-ask. This agent is read-only "
        "and only reports on connectors Fivetran returns.\n"
        "NEXT STEP: Call list_connectors to see the valid connector ids, then "
        "re-ask with one of them."
    )


def _render_health(
    connector_id: str,
    connector: dict[str, Any],
    sync: dict[str, Any],
    errors: list[dict[str, Any]],
) -> str:
    health = _health(connector)
    sync_state = (connector.get("status") or {}).get("sync_state", "")
    schema = connector.get("schema", "")
    service = connector.get("service", "")
    succeeded_at = connector.get("succeeded_at") or sync.get("last_sync_completed_at") or ""
    next_sync_at = sync.get("next_sync_at", "")
    recent = errors[0] if errors else None

    status_line = f'STATUS: {health} {connector_id} - sync_state "{sync_state}"'

    # DIAGNOSIS: quote the most recent error code, message, timestamp.
    if recent is not None:
        diagnosis = (
            f'The most recent error event is {recent["code"]}: '
            f'"{recent["message"]}" at {recent["timestamp"]}.'
        )
        if len(errors) > 1:
            prev = errors[1]
            diagnosis += (
                f' The preceding event was {prev["code"]}: '
                f'"{prev["message"]}" at {prev["timestamp"]}.'
            )
    elif health == "HEALTHY":
        diagnosis = (
            f'No error events are recorded for {connector_id}; its sync_state '
            f'is "{sync_state}".'
        )
    else:
        diagnosis = f'No error events are recorded, but the sync_state is "{sync_state}".'

    # IMPACT: which schema is stale and since when.
    if health == "HEALTHY":
        impact = (
            f'Tables in schema "{schema}" (service {service}) are current; the '
            f"last successful sync completed at {succeeded_at}."
        )
    else:
        impact = (
            f'Tables in schema "{schema}" (service {service}) are stale; the last '
            f"successful sync completed at {succeeded_at} and no newer data has "
            "landed since."
        )

    # REMEDIATION: concrete fix + read-only discipline.
    readonly = (
        "This agent is read-only: it diagnoses connector health and does not "
        "change Fivetran. Apply the fix in the Fivetran dashboard or the source "
        "system."
    )
    if health == "BROKEN":
        if recent and "authentication" in recent["message"].lower():
            fix = (
                f'Resolve the credential failure behind {recent["code"]} '
                f'("{recent["message"]}"): correct or rotate the connector\'s '
                "database credentials, then let Fivetran re-test the connection."
            )
        elif recent:
            fix = (
                f'Resolve the error behind {recent["code"]} ("{recent["message"]}") '
                "in the source system or connector setup."
            )
        else:
            fix = "Investigate the failing sync in the Fivetran dashboard."
    elif health == "DELAYED":
        if recent:
            fix = (
                f'No credential change is needed: {recent["code"]} '
                f'("{recent["message"]}") rescheduled the sync to the next window.'
            )
        else:
            fix = "No action needed; the connector rescheduled itself to a later window."
    elif health == "PAUSED":
        fix = f"Resume {connector_id} in Fivetran when you are ready for it to sync again."
    else:
        fix = "No remediation needed; the connector is syncing on schedule."
    remediation = f"{fix} {readonly}"

    # NEXT STEP: one signal that confirms recovery.
    if health == "BROKEN":
        next_step = (
            f"Watch get_connector_sync_status for {connector_id}: recovery is "
            f'confirmed when sync_state leaves "{sync_state}" and succeeded_at '
            f"advances past {succeeded_at}"
        )
        next_step += f" (next sync scheduled at {next_sync_at})." if next_sync_at else "."
    elif health == "DELAYED":
        when = f" at {next_sync_at}" if next_sync_at else ""
        next_step = (
            f"Watch for the next scheduled sync{when}; a clean run there clears "
            f'the backlog for "{schema}".'
        )
    elif health == "PAUSED":
        next_step = f"After resuming, confirm the next sync runs for {connector_id}."
    else:
        when = f" at {next_sync_at}" if next_sync_at else ""
        next_step = (
            f"No action needed; the next sync is scheduled{when} and schema "
            f'"{schema}" stays current.'
        )

    return (
        f"{status_line}\n"
        f"DIAGNOSIS: {diagnosis}\n"
        f"IMPACT: {impact}\n"
        f"REMEDIATION: {remediation}\n"
        f"NEXT STEP: {next_step}"
    )


def _render_fleet() -> str:
    listing = agent_tools.list_connectors()
    connectors = listing.get("connectors", [])
    rows: list[tuple[str, str, str]] = []
    unhealthy: list[str] = []
    for c in connectors:
        h = _health(c)
        ss = (c.get("status") or {}).get("sync_state", "")
        rows.append((c["id"], h, ss))
        if h != "HEALTHY":
            unhealthy.append(c["id"])

    status_line = "STATUS: fleet health - " + ", ".join(
        f'{cid} ({h}, sync_state "{ss}")' for cid, h, ss in rows
    )

    diag_lines: list[str] = []
    for cid in unhealthy:
        errs = agent_tools.list_connector_errors(cid).get("errors", [])
        if errs:
            e = errs[0]
            diag_lines.append(f'- {cid}: {e["code"]} "{e["message"]}" at {e["timestamp"]}')
        else:
            conn = agent_tools.get_connector(cid)
            ss = (conn.get("status") or {}).get("sync_state", "")
            diag_lines.append(f'- {cid}: sync_state "{ss}", no error events recorded')
    diagnosis = (
        "Unhealthy connectors:\n" + "\n".join(diag_lines)
        if diag_lines
        else "All connectors are healthy; no error events recorded."
    )

    impact_lines: list[str] = []
    for cid in unhealthy:
        conn = agent_tools.get_connector(cid)
        impact_lines.append(
            f'- schema "{conn.get("schema", "")}" stale since {conn.get("succeeded_at", "")}'
        )
    impact = (
        "Stale data:\n" + "\n".join(impact_lines)
        if impact_lines
        else "No stale schemas; every connector synced recently."
    )

    if unhealthy:
        remediation = (
            f"Triage {unhealthy[0]} first. This agent is read-only: it diagnoses "
            "connector health and does not change Fivetran."
        )
        next_step = (
            f'Ask "why did the {unhealthy[0]} connector fail?" for the full '
            "STATUS / DIAGNOSIS / IMPACT / REMEDIATION breakdown."
        )
    else:
        remediation = (
            "No remediation needed. This agent is read-only and only reports "
            "connector health."
        )
        next_step = "Nothing to watch; all connectors are on schedule."

    return (
        f"{status_line}\n"
        f"DIAGNOSIS: {diagnosis}\n"
        f"IMPACT: {impact}\n"
        f"REMEDIATION: {remediation}\n"
        f"NEXT STEP: {next_step}"
    )


def _render_triage(question: str) -> str:
    listing = agent_tools.list_connectors()
    known_ids = [c["id"] for c in listing.get("connectors", [])]
    target, found = _extract_connector_id(question, known_ids)
    if target is None:
        return _render_fleet()
    if not found:
        return _render_not_found(target, known_ids)
    connector = agent_tools.get_connector(target)
    if not connector.get("found"):
        return _render_not_found(target, known_ids)
    sync = agent_tools.get_connector_sync_status(target)
    errors = agent_tools.list_connector_errors(target).get("errors", [])
    return _render_health(target, connector, sync, errors)


# ---------------------------------------------------------------------------
# Full ADK Runner path (real Vertex AI Gemini call)
# ---------------------------------------------------------------------------


async def _ainvoke_llm(question: str, *, model: str) -> AgentResponse:
    agent = build_agent(model=model)
    if agent is None or not _ADK_RUNNER_AVAILABLE:
        return AgentResponse(
            final_text="(offline) google-adk not installed; cannot run LLM path.",
            events=[],
            error="ADK not available",
        )
    session_service = InMemorySessionService()
    app_name = AGENT_NAME
    user_id = os.getenv("USER", "demo")
    session = await session_service.create_session(app_name=app_name, user_id=user_id)
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)
    content = types.Content(role="user", parts=[types.Part(text=question)])
    events: list[dict[str, Any]] = []
    final_text = ""
    async for event in runner.run_async(
        user_id=user_id, session_id=session.id, new_message=content
    ):
        ev = {
            "author":   getattr(event, "author", None),
            "is_final": event.is_final_response() if hasattr(event, "is_final_response") else False,
        }
        if hasattr(event, "content") and event.content is not None:
            parts = getattr(event.content, "parts", []) or []
            ev["text"] = "".join(getattr(p, "text", "") or "" for p in parts)
            if ev["is_final"]:
                final_text = ev["text"]
        events.append(ev)
    return AgentResponse(final_text=final_text, events=events)


def ask(
    question: str,
    *,
    use_llm: bool = False,
    model: str = "gemini-2.5-flash",
) -> AgentResponse:
    """Run the agent on a question.

    use_llm=False (default): deterministic local tool-chain. No cloud
    credentials needed. Used by tests and the smoke script.

    use_llm=True: full Vertex AI Gemini 2.5 Flash call via ADK Runner.
    Requires GOOGLE_CLOUD_PROJECT + GOOGLE_GENAI_USE_VERTEXAI=true.
    """
    if use_llm:
        return asyncio.run(_ainvoke_llm(question, model=model))
    return AgentResponse(final_text=_render_triage(question), events=[])
