"""Smoke tests for agent build + end-to-end deterministic triage.

Written with the standard-library ``unittest`` framework so the core
verbatim-contract tests run with zero third-party dependencies::

    python -m unittest discover -s tests

The ADK-construction test is skipped when ``google-adk`` is not installed,
so the suite stays green in a minimal environment. CI installs the full
deps and exercises the ADK path. These tests also run under pytest.
"""

import os
import unittest

os.environ.setdefault("GEMINI_FIVETRAN_STUB", "1")

from gemini_fivetran_agent.agent import _ADK_AVAILABLE, build_agent  # noqa: E402
from gemini_fivetran_agent.runner import ask  # noqa: E402


class AgentBuildTest(unittest.TestCase):
    @unittest.skipUnless(_ADK_AVAILABLE, "google-adk not installed")
    def test_agent_constructs_with_four_tools(self) -> None:
        agent = build_agent()
        self.assertIsNotNone(agent)
        self.assertEqual(agent.name, "gemini_fivetran_agent")
        tools = list(getattr(agent, "tools", []) or [])
        # Four FunctionTool wrappers in stub mode.
        self.assertEqual(len(tools), 4)


class BrokenConnectorTest(unittest.TestCase):
    def test_quotes_verbatim_evidence(self) -> None:
        """The killer test: triaging postgres_prod must report BROKEN and
        quote the failing sync_state, the error message and code, the
        schema, and the timestamps byte-for-byte."""
        resp = ask("Why did the postgres_prod connector fail?")
        text = resp.final_text or ""
        upper = text.upper()
        for section in ("STATUS", "DIAGNOSIS", "IMPACT", "REMEDIATION", "NEXT STEP"):
            self.assertIn(section, upper, f"missing section: {section}")
        self.assertIn("BROKEN", upper)
        self.assertIn("postgres_prod", text)
        # Verbatim evidence.
        self.assertIn('password authentication failed for user "fivetran"', text)
        self.assertIn("sync_failure", text)
        self.assertIn("public_prod", text)
        self.assertIn("2026-05-28T06:14:22Z", text)
        self.assertIn("2026-05-27T06:02:10Z", text)
        # Read-only discipline must be stated.
        self.assertIn("read-only", text)


class HealthyConnectorTest(unittest.TestCase):
    def test_reports_healthy(self) -> None:
        resp = ask("is stripe_billing healthy?")
        text = resp.final_text or ""
        self.assertIn("HEALTHY", text.upper())
        self.assertIn("stripe_billing", text)
        self.assertIn("stripe", text)
        # Must NOT drag in the broken connector's evidence.
        self.assertNotIn("password authentication failed", text)
        self.assertNotIn("BROKEN", text.upper())


class DelayedConnectorTest(unittest.TestCase):
    def test_quotes_rate_limit(self) -> None:
        resp = ask("what's wrong with salesforce_crm?")
        text = resp.final_text or ""
        self.assertIn("DELAYED", text.upper())
        self.assertIn("salesforce_crm", text)
        self.assertIn("Salesforce REST API request limit reached", text)
        self.assertIn("api_limit", text)
        # Not the postgres failure.
        self.assertNotIn("password authentication failed", text)


class UnknownConnectorTest(unittest.TestCase):
    def test_no_hallucination(self) -> None:
        """Negative test: a connector that does not exist must not get a
        diagnosis or invented evidence."""
        resp = ask("why did the mongo_atlas connector fail?")
        text = resp.final_text or ""
        self.assertIn("UNKNOWN", text.upper())
        self.assertIn("mongo_atlas", text)
        # Must not invent the canned evidence.
        self.assertNotIn("password authentication failed", text)
        self.assertNotIn("public_prod", text)
        self.assertNotIn("BROKEN", text.upper())


class FleetSummaryTest(unittest.TestCase):
    def test_lists_unhealthy_first(self) -> None:
        resp = ask("which connectors are unhealthy?")
        text = resp.final_text or ""
        upper = text.upper()
        for section in ("STATUS", "DIAGNOSIS", "IMPACT", "REMEDIATION", "NEXT STEP"):
            self.assertIn(section, upper)
        # All three connectors appear in the fleet status line.
        self.assertIn("postgres_prod", text)
        self.assertIn("salesforce_crm", text)
        self.assertIn("stripe_billing", text)
        # The broken one is the one to triage first.
        self.assertIn("Triage postgres_prod first", text)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
