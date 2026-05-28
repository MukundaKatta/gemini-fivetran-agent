"""Hand-written fixtures shaped like the Fivetran MCP server's tool output.

The shapes mirror the read-only Fivetran connector operations:
`list_connectors`, `get_connector`, `get_connector_sync_status`, and
`list_connector_errors`. Fields follow the Fivetran REST connector
object (`status.sync_state`, `succeeded_at`, `failed_at`,
`failure_reason`, `schema`, `service`). Keeping the shape identical to
the real MCP server lets the four agent tools (in tools.py) hold a single
code path for both stub and real modes.

Every connector id, error message, code, schema name, and timestamp the
agent quotes back to the user MUST appear in this file byte-for-byte.
"""

from __future__ import annotations

from typing import Any


# Three connectors on a small analytics account: one broken (auth), one
# delayed (rate-limited), one healthy.
_CONNECTORS: dict[str, dict[str, Any]] = {
    "postgres_prod": {
        "id":             "postgres_prod",
        "service":        "postgres",
        "schema":         "public_prod",
        "paused":         False,
        "sync_frequency": 360,
        "status": {
            "setup_state":  "connected",
            "sync_state":   "error",
            "update_state": "delayed",
        },
        "succeeded_at":   "2026-05-27T06:02:10Z",
        "failed_at":      "2026-05-28T06:14:22Z",
        "failure_reason": 'FATAL: password authentication failed for user "fivetran"',
    },
    "salesforce_crm": {
        "id":             "salesforce_crm",
        "service":        "salesforce",
        "schema":         "salesforce",
        "paused":         False,
        "sync_frequency": 60,
        "status": {
            "setup_state":  "connected",
            "sync_state":   "rescheduled",
            "update_state": "delayed",
        },
        "succeeded_at":   "2026-05-28T02:00:00Z",
        "failed_at":      None,
        "failure_reason": "",
    },
    "stripe_billing": {
        "id":             "stripe_billing",
        "service":        "stripe",
        "schema":         "stripe",
        "paused":         False,
        "sync_frequency": 15,
        "status": {
            "setup_state":  "connected",
            "sync_state":   "scheduled",
            "update_state": "on_schedule",
        },
        "succeeded_at":   "2026-05-28T07:30:00Z",
        "failed_at":      None,
        "failure_reason": "",
    },
}


# Sync-status detail per connector.
_SYNC_STATUS: dict[str, dict[str, Any]] = {
    "postgres_prod": {
        "id":                     "postgres_prod",
        "sync_state":             "error",
        "last_sync_completed_at": "2026-05-27T06:02:10Z",
        "next_sync_at":           "2026-05-28T12:14:22Z",
        "is_historical_sync":     False,
        "failure_reason":         'FATAL: password authentication failed for user "fivetran"',
    },
    "salesforce_crm": {
        "id":                     "salesforce_crm",
        "sync_state":             "rescheduled",
        "last_sync_completed_at": "2026-05-28T02:00:00Z",
        "next_sync_at":           "2026-05-28T08:00:00Z",
        "is_historical_sync":     False,
        "failure_reason":         "",
    },
    "stripe_billing": {
        "id":                     "stripe_billing",
        "sync_state":             "scheduled",
        "last_sync_completed_at": "2026-05-28T07:30:00Z",
        "next_sync_at":           "2026-05-28T07:45:00Z",
        "is_historical_sync":     False,
        "failure_reason":         "",
    },
}


# Recent error events per connector (newest first).
_ERRORS: dict[str, list[dict[str, Any]]] = {
    "postgres_prod": [
        {
            "code":      "sync_failure",
            "message":   'FATAL: password authentication failed for user "fivetran"',
            "timestamp": "2026-05-28T06:14:22Z",
        },
        {
            "code":      "connection_test_failure",
            "message":   "Unable to connect to host db-prod.internal:5432",
            "timestamp": "2026-05-28T06:14:20Z",
        },
    ],
    "salesforce_crm": [
        {
            "code":      "api_limit",
            "message":   "Salesforce REST API request limit reached; sync rescheduled to the next window",
            "timestamp": "2026-05-28T02:05:00Z",
        },
    ],
    "stripe_billing": [],
}


# ---------------------------------------------------------------------------
# Stub responses (Fivetran-MCP-shaped envelopes)
# ---------------------------------------------------------------------------


def stub_list_connectors() -> list[dict[str, Any]]:
    """Mirror of the MCP `list_connectors` tool: a list of connector
    summaries with id, service, schema, paused, and status."""
    out: list[dict[str, Any]] = []
    for cid in sorted(_CONNECTORS):
        c = _CONNECTORS[cid]
        out.append(
            {
                "id":      c["id"],
                "service": c["service"],
                "schema":  c["schema"],
                "paused":  c["paused"],
                "status":  dict(c["status"]),
            }
        )
    return out


def stub_get_connector(connector_id: str) -> dict[str, Any]:
    """Mirror of the MCP `get_connector` tool: full connector detail or a
    found=False envelope when the id is unknown."""
    c = _CONNECTORS.get(connector_id)
    if c is None:
        return {"id": connector_id, "found": False}
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in c.items()}
    out["found"] = True
    return out


def stub_get_connector_sync_status(connector_id: str) -> dict[str, Any]:
    """Mirror of the MCP `get_connector_sync_status` tool."""
    s = _SYNC_STATUS.get(connector_id)
    if s is None:
        return {"id": connector_id, "found": False}
    out = dict(s)
    out["found"] = True
    return out


def stub_list_connector_errors(connector_id: str) -> dict[str, Any]:
    """Mirror of the MCP `list_connector_errors` tool."""
    if connector_id not in _CONNECTORS:
        return {"id": connector_id, "found": False, "errors": []}
    return {
        "id":     connector_id,
        "found":  True,
        "errors": [dict(e) for e in _ERRORS.get(connector_id, [])],
    }
