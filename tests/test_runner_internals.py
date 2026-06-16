"""Unit tests for the deterministic renderer's internals.

These exercise the pure helper functions in ``runner.py`` directly with
constructed connector payloads, so branches the canned fixtures do not
reach (PAUSED, a healthy connector with no error events, error-free
non-healthy states, connector-id extraction) are still covered.

Standard-library ``unittest`` only -- runs with::

    python -m unittest discover -s tests
"""

import os
import unittest

os.environ.setdefault("GEMINI_FIVETRAN_STUB", "1")

from gemini_fivetran_agent.runner import (  # noqa: E402
    _extract_connector_id,
    _health,
    _render_health,
    _render_not_found,
    ask,
)


class HealthClassificationTest(unittest.TestCase):
    def test_paused_takes_precedence_over_sync_state(self) -> None:
        c = {"paused": True, "status": {"sync_state": "error"}}
        self.assertEqual(_health(c), "PAUSED")

    def test_error_is_broken(self) -> None:
        self.assertEqual(_health({"status": {"sync_state": "error"}}), "BROKEN")

    def test_rescheduled_and_delayed_are_delayed(self) -> None:
        self.assertEqual(_health({"status": {"sync_state": "rescheduled"}}), "DELAYED")
        self.assertEqual(_health({"status": {"sync_state": "delayed"}}), "DELAYED")

    def test_scheduled_is_healthy(self) -> None:
        self.assertEqual(_health({"status": {"sync_state": "scheduled"}}), "HEALTHY")

    def test_missing_status_is_healthy(self) -> None:
        # A connector with no status block must not raise.
        self.assertEqual(_health({}), "HEALTHY")
        self.assertEqual(_health({"status": None}), "HEALTHY")


class ConnectorIdExtractionTest(unittest.TestCase):
    known = ["postgres_prod", "salesforce_crm", "stripe_billing"]

    def test_known_id_is_found(self) -> None:
        cid, found = _extract_connector_id(
            "why did postgres_prod fail?", self.known
        )
        self.assertEqual(cid, "postgres_prod")
        self.assertTrue(found)

    def test_unknown_connector_shaped_token_is_not_found(self) -> None:
        cid, found = _extract_connector_id(
            "why did mongo_atlas fail?", self.known
        )
        self.assertEqual(cid, "mongo_atlas")
        self.assertFalse(found)

    def test_no_connector_token_returns_none(self) -> None:
        cid, found = _extract_connector_id("which connectors are down?", self.known)
        self.assertIsNone(cid)
        self.assertFalse(found)

    def test_empty_question_returns_none(self) -> None:
        cid, found = _extract_connector_id("", self.known)
        self.assertIsNone(cid)
        self.assertFalse(found)


class RenderHealthBranchTest(unittest.TestCase):
    def test_paused_branch(self) -> None:
        connector = {
            "paused": True,
            "service": "postgres",
            "schema": "public_prod",
            "succeeded_at": "2026-05-27T06:02:10Z",
            "status": {"sync_state": "paused"},
        }
        sync = {"next_sync_at": ""}
        out = _render_health("postgres_prod", connector, sync, errors=[])
        self.assertIn("STATUS: PAUSED postgres_prod", out)
        self.assertIn("Resume postgres_prod", out)
        self.assertIn("read-only", out)
        # No invented error evidence when there are no error events.
        self.assertNotIn("most recent error event is", out)

    def test_healthy_with_no_errors_branch(self) -> None:
        connector = {
            "paused": False,
            "service": "stripe",
            "schema": "stripe",
            "succeeded_at": "2026-05-28T07:30:00Z",
            "status": {"sync_state": "scheduled"},
        }
        sync = {"next_sync_at": "2026-05-28T07:45:00Z"}
        out = _render_health("stripe_billing", connector, sync, errors=[])
        self.assertIn("STATUS: HEALTHY stripe_billing", out)
        self.assertIn("No error events are recorded", out)
        self.assertIn("are current", out)
        self.assertIn("2026-05-28T07:45:00Z", out)

    def test_broken_falls_back_to_sync_status_completed_at(self) -> None:
        """When the connector detail has no succeeded_at, the renderer must
        fall back to the sync-status last_sync_completed_at rather than
        emitting an empty timestamp."""
        connector = {
            "paused": False,
            "service": "postgres",
            "schema": "public_prod",
            "status": {"sync_state": "error"},
        }
        sync = {
            "last_sync_completed_at": "2026-05-27T06:02:10Z",
            "next_sync_at": "2026-05-28T12:14:22Z",
        }
        errors = [
            {
                "code": "sync_failure",
                "message": "boom",
                "timestamp": "2026-05-28T06:14:22Z",
            }
        ]
        out = _render_health("postgres_prod", connector, sync, errors)
        self.assertIn("STATUS: BROKEN", out)
        self.assertIn("2026-05-27T06:02:10Z", out)


class RenderNotFoundTest(unittest.TestCase):
    def test_lists_known_ids_and_sets_unknown(self) -> None:
        out = _render_not_found("mongo_atlas", ["postgres_prod", "stripe_billing"])
        self.assertIn("STATUS: UNKNOWN mongo_atlas", out)
        self.assertIn("postgres_prod", out)
        self.assertIn("stripe_billing", out)
        # No invented diagnosis for a connector that does not exist.
        self.assertIn("Not assessed", out)


class AskContractTest(unittest.TestCase):
    def test_offline_ask_returns_no_events_and_no_error(self) -> None:
        resp = ask("why did postgres_prod fail?")
        self.assertEqual(resp.events, [])
        self.assertIsNone(resp.error)
        self.assertTrue(resp.final_text)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
