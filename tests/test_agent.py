"""Smoke tests for agent build + end-to-end deterministic triage.

The ADK-construction test is skipped when google-adk is not installed so
the core verbatim-contract tests stay green in a minimal venv. CI
installs the full deps and exercises the ADK path.
"""

import pytest

from gemini_fivetran_agent.agent import build_agent, _ADK_AVAILABLE
from gemini_fivetran_agent.runner import ask


adk_required = pytest.mark.skipif(
    not _ADK_AVAILABLE, reason="google-adk not installed"
)


@adk_required
def test_agent_constructs_with_four_tools():
    agent = build_agent()
    assert agent is not None
    assert agent.name == "gemini_fivetran_agent"
    tools = list(getattr(agent, "tools", []) or [])
    # Four FunctionTool wrappers in stub mode.
    assert len(tools) == 4


def test_broken_connector_quotes_verbatim_evidence():
    """The killer test: triaging postgres_prod must report BROKEN and quote
    the failing sync_state, the error message and code, the schema, and the
    timestamps byte-for-byte."""
    resp = ask("Why did the postgres_prod connector fail?")
    text = resp.final_text or ""
    upper = text.upper()
    for section in ("STATUS", "DIAGNOSIS", "IMPACT", "REMEDIATION", "NEXT STEP"):
        assert section in upper, f"missing section: {section}"
    assert "BROKEN" in upper
    assert "postgres_prod" in text
    # Verbatim evidence.
    assert 'password authentication failed for user "fivetran"' in text
    assert "sync_failure" in text
    assert "public_prod" in text
    assert "2026-05-28T06:14:22Z" in text
    assert "2026-05-27T06:02:10Z" in text
    # Read-only discipline must be stated.
    assert "read-only" in text


def test_healthy_connector_reports_healthy():
    resp = ask("is stripe_billing healthy?")
    text = resp.final_text or ""
    assert "HEALTHY" in text.upper()
    assert "stripe_billing" in text
    assert "stripe" in text
    # Must NOT drag in the broken connector's evidence.
    assert "password authentication failed" not in text
    assert "BROKEN" not in text.upper()


def test_delayed_connector_quotes_rate_limit():
    resp = ask("what's wrong with salesforce_crm?")
    text = resp.final_text or ""
    assert "DELAYED" in text.upper()
    assert "salesforce_crm" in text
    assert "Salesforce REST API request limit reached" in text
    assert "api_limit" in text
    # Not the postgres failure.
    assert "password authentication failed" not in text


def test_no_hallucination_for_unknown_connector():
    """Negative test: a connector that does not exist must not get a
    diagnosis or invented evidence."""
    resp = ask("why did the mongo_atlas connector fail?")
    text = resp.final_text or ""
    assert "UNKNOWN" in text.upper()
    assert "mongo_atlas" in text
    # Must not invent the canned evidence.
    assert "password authentication failed" not in text
    assert "public_prod" not in text
    assert "BROKEN" not in text.upper()


def test_fleet_summary_lists_unhealthy_first():
    resp = ask("which connectors are unhealthy?")
    text = resp.final_text or ""
    upper = text.upper()
    for section in ("STATUS", "DIAGNOSIS", "IMPACT", "REMEDIATION", "NEXT STEP"):
        assert section in upper
    # All three connectors appear in the fleet status line.
    assert "postgres_prod" in text
    assert "salesforce_crm" in text
    assert "stripe_billing" in text
    # The broken one is the one to triage first.
    assert "Triage postgres_prod first" in text
