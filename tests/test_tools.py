"""Unit tests for the four agent tools, asserting Fivetran-MCP-shaped fields.

Stub mode is forced by conftest.py so these run with zero Fivetran setup.
"""

from gemini_fivetran_agent.tools import (
    get_connector,
    get_connector_sync_status,
    list_connector_errors,
    list_connectors,
)


# ---------------------------------------------------------------------------
# Tool 1: list_connectors
# ---------------------------------------------------------------------------


def test_list_connectors_returns_three_connectors():
    payload = list_connectors()
    ids = [c["id"] for c in payload["connectors"]]
    assert ids == ["postgres_prod", "salesforce_crm", "stripe_billing"]
    for c in payload["connectors"]:
        assert set(c.keys()) >= {"id", "service", "schema", "paused", "status"}
        assert "sync_state" in c["status"]


# ---------------------------------------------------------------------------
# Tool 2: get_connector
# ---------------------------------------------------------------------------


def test_get_connector_postgres_prod_is_broken():
    c = get_connector("postgres_prod")
    assert c["found"] is True
    assert c["id"] == "postgres_prod"
    assert c["service"] == "postgres"
    assert c["schema"] == "public_prod"
    assert c["status"]["sync_state"] == "error"
    assert c["failure_reason"] == 'FATAL: password authentication failed for user "fivetran"'
    assert c["succeeded_at"] == "2026-05-27T06:02:10Z"


def test_get_connector_stripe_billing_is_healthy():
    c = get_connector("stripe_billing")
    assert c["found"] is True
    assert c["status"]["sync_state"] == "scheduled"
    assert c["schema"] == "stripe"
    assert c["failure_reason"] == ""


def test_get_connector_missing_returns_not_found():
    c = get_connector("mongo_atlas")
    assert c["found"] is False
    assert "service" not in c


# ---------------------------------------------------------------------------
# Tool 3: get_connector_sync_status
# ---------------------------------------------------------------------------


def test_get_connector_sync_status_postgres_prod():
    s = get_connector_sync_status("postgres_prod")
    assert s["found"] is True
    assert s["sync_state"] == "error"
    assert s["last_sync_completed_at"] == "2026-05-27T06:02:10Z"
    assert s["next_sync_at"] == "2026-05-28T12:14:22Z"


def test_get_connector_sync_status_missing_returns_not_found():
    s = get_connector_sync_status("mongo_atlas")
    assert s["found"] is False


# ---------------------------------------------------------------------------
# Tool 4: list_connector_errors
# ---------------------------------------------------------------------------


def test_list_connector_errors_postgres_prod_newest_first():
    res = list_connector_errors("postgres_prod")
    assert res["found"] is True
    errors = res["errors"]
    assert len(errors) == 2
    # Newest first.
    assert errors[0]["code"] == "sync_failure"
    assert errors[0]["message"] == 'FATAL: password authentication failed for user "fivetran"'
    assert errors[0]["timestamp"] == "2026-05-28T06:14:22Z"
    assert errors[1]["code"] == "connection_test_failure"


def test_list_connector_errors_healthy_connector_is_empty():
    res = list_connector_errors("stripe_billing")
    assert res["found"] is True
    assert res["errors"] == []


def test_list_connector_errors_missing_returns_not_found():
    res = list_connector_errors("mongo_atlas")
    assert res["found"] is False
    assert res["errors"] == []


# ---------------------------------------------------------------------------
# Cross-tool consistency
# ---------------------------------------------------------------------------


def test_failure_reason_matches_most_recent_error_message():
    """The connector's failure_reason must be byte-for-byte the most recent
    error message the agent quotes."""
    c = get_connector("postgres_prod")
    errors = list_connector_errors("postgres_prod")["errors"]
    assert c["failure_reason"] == errors[0]["message"]
