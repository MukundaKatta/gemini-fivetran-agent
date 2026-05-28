"""gemini-fivetran-agent: ADK Gemini 2.5 Flash agent that triages the
health of Fivetran data-pipeline connectors. It reads connector status,
sync state, and recent error events, then reports STATUS / DIAGNOSIS /
IMPACT / REMEDIATION with byte-for-byte verbatim evidence (connector
ids, error messages, schema names, timestamps)."""

__version__ = "0.1.0"
