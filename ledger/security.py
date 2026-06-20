"""
security.py
-----------
Three security controls for Ledger, each aimed at a specific risk:

1. PII / financial-data REDACTION  -> stop sensitive data leaking into logs/prompts.
2. LEAST-PRIVILEGE tool access      -> each agent only gets the tools its job needs.
3. HUMAN-ESCALATION value gate      -> the most expensive mistake (auto-approving a
                                       large bad payment) is made structurally impossible.

All three are deterministic and unit-tested (see tests/test_security.py).
"""

from __future__ import annotations
import os
import re
from typing import Any

# --- Control 3: human-escalation value gate -------------------------------
# Items at/above this amount can NEVER be auto-approved; they are always
# routed to a human. Configurable via env var so it is not hard-coded.
HIGH_VALUE_THRESHOLD = float(os.getenv("LEDGER_HIGH_VALUE_THRESHOLD", "10000"))


def must_escalate_on_value(amount: float) -> bool:
    """Return True if the item's value forces a human review regardless of content."""
    return amount >= HIGH_VALUE_THRESHOLD


# --- Control 1: redaction ---------------------------------------------------
# Keys whose values are sensitive and should never appear in logs or prompts.
_SENSITIVE_KEYS = {
    "account_number", "bank_account", "iban", "card_number",
    "ssn", "tax_id", "email", "phone", "vendor_bank",
}
# Patterns that look like card / long account numbers even in free text.
_CARD_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")


def _mask(value: str) -> str:
    s = str(value)
    if len(s) <= 4:
        return "****"
    return "****" + s[-4:]  # keep last 4 only, for traceability


def redact(obj: Any) -> Any:
    """
    Return a deep copy of obj with sensitive fields masked. Used before ANYTHING
    is written to a log or placed into a model prompt. Recurses through dicts/lists.
    """
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k.lower() in _SENSITIVE_KEYS:
                out[k] = _mask(v)
            else:
                out[k] = redact(v)
        return out
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        s = _CARD_RE.sub("****REDACTED****", obj)
        s = _EMAIL_RE.sub("****@redacted****", s)
        return s
    return obj


# --- Control 2: least-privilege tool access --------------------------------
# The single source of truth for which agent may call which tool. The
# orchestrator uses this to wire each agent, and tool calls are checked
# against it at runtime. The decision agent can WRITE a decision but cannot
# READ raw transaction/bank data, for example.
TOOL_ACCESS: dict[str, set[str]] = {
    "intake":   set(),                       # pure transformation, no data tools
    "policy":   {"get_policy"},              # may read policy only
    "anomaly":  {"search_transactions"},     # may read history only
    "decision": {"record_decision"},         # may write the outcome only
}


def assert_allowed(agent: str, tool: str) -> None:
    """Raise if `agent` is not permitted to call `tool`. Enforces least privilege."""
    if tool not in TOOL_ACCESS.get(agent, set()):
        raise PermissionError(
            f"least-privilege violation: agent '{agent}' may not call tool '{tool}'"
        )
