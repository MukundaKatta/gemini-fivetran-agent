"""End-to-end smoke test for gemini-fivetran-agent in stub mode.

Runs the deterministic tool chain (list_connectors -> get_connector ->
get_connector_sync_status -> list_connector_errors -> rendered 5-section
health report) on the canned demo connector and asserts every
load-bearing string is present.

Usage:
    GEMINI_FIVETRAN_STUB=1 .venv/bin/python smoke.py
"""

from __future__ import annotations

import os
import sys

# Stub mode by default.
os.environ.setdefault("GEMINI_FIVETRAN_STUB", "1")

from gemini_fivetran_agent.runner import ask  # noqa: E402


QUESTION = "Why did the postgres_prod connector fail?"


def main() -> int:
    print("== gemini-fivetran-agent smoke ==")
    print(f"stub_mode={os.environ.get('GEMINI_FIVETRAN_STUB')}")
    print()
    print(f"> {QUESTION}")
    print()
    resp = ask(QUESTION, use_llm=False)
    print("--- FINAL TEXT ---")
    print(resp.final_text)
    print("--- END FINAL TEXT ---")
    print()
    text = resp.final_text or ""
    upper = text.upper()
    checks = {
        "has STATUS section":              "STATUS" in upper,
        "has DIAGNOSIS section":           "DIAGNOSIS" in upper,
        "has IMPACT section":              "IMPACT" in upper,
        "has REMEDIATION section":         "REMEDIATION" in upper,
        "has NEXT STEP section":           "NEXT STEP" in upper,
        "status is BROKEN":                "BROKEN" in upper,
        "names postgres_prod":             "postgres_prod" in text,
        "quotes sync_state error":         '"error"' in text,
        "quotes auth failure message":     'password authentication failed for user "fivetran"' in text,
        "quotes sync_failure code":        "sync_failure" in text,
        "quotes public_prod schema":       "public_prod" in text,
        "quotes failed_at timestamp":      "2026-05-28T06:14:22Z" in text,
        "quotes succeeded_at timestamp":   "2026-05-27T06:02:10Z" in text,
        "states read-only":                "read-only" in text,
    }
    print("--- CHECKS ---")
    for label, ok in checks.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
