"""Unit tests for the four agent tools, asserting Fivetran-MCP-shaped fields.

Written with the standard-library ``unittest`` framework so they run with
zero third-party dependencies::

    python -m unittest discover -s tests

(they also run under pytest, which collects ``unittest.TestCase`` natively).
Stub mode is forced at import time so these run with zero Fivetran setup.
"""

import os
import unittest

os.environ.setdefault("GEMINI_FIVETRAN_STUB", "1")

from gemini_fivetran_agent.tools import (  # noqa: E402
    get_connector,
    get_connector_sync_status,
    list_connector_errors,
    list_connectors,
)


class ListConnectorsTest(unittest.TestCase):
    def test_returns_three_connectors(self) -> None:
        payload = list_connectors()
        ids = [c["id"] for c in payload["connectors"]]
        self.assertEqual(ids, ["postgres_prod", "salesforce_crm", "stripe_billing"])
        for c in payload["connectors"]:
            self.assertGreaterEqual(
                set(c.keys()), {"id", "service", "schema", "paused", "status"}
            )
            self.assertIn("sync_state", c["status"])


class GetConnectorTest(unittest.TestCase):
    def test_postgres_prod_is_broken(self) -> None:
        c = get_connector("postgres_prod")
        self.assertIs(c["found"], True)
        self.assertEqual(c["id"], "postgres_prod")
        self.assertEqual(c["service"], "postgres")
        self.assertEqual(c["schema"], "public_prod")
        self.assertEqual(c["status"]["sync_state"], "error")
        self.assertEqual(
            c["failure_reason"],
            'FATAL: password authentication failed for user "fivetran"',
        )
        self.assertEqual(c["succeeded_at"], "2026-05-27T06:02:10Z")

    def test_stripe_billing_is_healthy(self) -> None:
        c = get_connector("stripe_billing")
        self.assertIs(c["found"], True)
        self.assertEqual(c["status"]["sync_state"], "scheduled")
        self.assertEqual(c["schema"], "stripe")
        self.assertEqual(c["failure_reason"], "")

    def test_missing_returns_not_found(self) -> None:
        c = get_connector("mongo_atlas")
        self.assertIs(c["found"], False)
        self.assertNotIn("service", c)

    def test_default_arg_is_treated_as_unknown(self) -> None:
        """Calling with no connector id must not blow up; it is simply
        an unknown id."""
        c = get_connector()
        self.assertIs(c["found"], False)


class GetConnectorSyncStatusTest(unittest.TestCase):
    def test_postgres_prod(self) -> None:
        s = get_connector_sync_status("postgres_prod")
        self.assertIs(s["found"], True)
        self.assertEqual(s["sync_state"], "error")
        self.assertEqual(s["last_sync_completed_at"], "2026-05-27T06:02:10Z")
        self.assertEqual(s["next_sync_at"], "2026-05-28T12:14:22Z")

    def test_missing_returns_not_found(self) -> None:
        s = get_connector_sync_status("mongo_atlas")
        self.assertIs(s["found"], False)


class ListConnectorErrorsTest(unittest.TestCase):
    def test_postgres_prod_newest_first(self) -> None:
        res = list_connector_errors("postgres_prod")
        self.assertIs(res["found"], True)
        errors = res["errors"]
        self.assertEqual(len(errors), 2)
        # Newest first.
        self.assertEqual(errors[0]["code"], "sync_failure")
        self.assertEqual(
            errors[0]["message"],
            'FATAL: password authentication failed for user "fivetran"',
        )
        self.assertEqual(errors[0]["timestamp"], "2026-05-28T06:14:22Z")
        self.assertEqual(errors[1]["code"], "connection_test_failure")

    def test_healthy_connector_is_empty(self) -> None:
        res = list_connector_errors("stripe_billing")
        self.assertIs(res["found"], True)
        self.assertEqual(res["errors"], [])

    def test_missing_returns_not_found(self) -> None:
        res = list_connector_errors("mongo_atlas")
        self.assertIs(res["found"], False)
        self.assertEqual(res["errors"], [])


class CrossToolConsistencyTest(unittest.TestCase):
    def test_failure_reason_matches_most_recent_error_message(self) -> None:
        """The connector's failure_reason must be byte-for-byte the most
        recent error message the agent quotes."""
        c = get_connector("postgres_prod")
        errors = list_connector_errors("postgres_prod")["errors"]
        self.assertEqual(c["failure_reason"], errors[0]["message"])

    def test_every_listed_connector_is_fetchable(self) -> None:
        """Every id from list_connectors must round-trip through
        get_connector / sync-status / errors as found=True. Guards against
        the listing and detail fixtures drifting apart."""
        for c in list_connectors()["connectors"]:
            cid = c["id"]
            self.assertIs(get_connector(cid)["found"], True, cid)
            self.assertIs(get_connector_sync_status(cid)["found"], True, cid)
            self.assertIs(list_connector_errors(cid)["found"], True, cid)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
