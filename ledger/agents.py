"""
agents.py
---------
The ADK multi-agent system -- the "intelligent" path. One orchestrator delegates
to four specialist agents, each with a narrow job and LEAST-PRIVILEGE tool access
(enforced by security.TOOL_ACCESS).

    Orchestrator
      |-- Intake & Normalization   (no tools; pure extraction)
      |-- Policy                    (get_policy)
      |-- Duplicate & Anomaly       (search_transactions)
      |-- Decision                  (record_decision)

Tools are given to the agents as plain Python functions (robust across ADK
versions). The SAME functions are exposed over MCP in mcp_server.py; to consume
them over MCP instead, swap the `tools=[...]` lists for an MCPToolset pointed at
`python -m ledger.mcp_server` (see README).

NOTE: running this path requires `pip install google-adk` and a Gemini key in
GOOGLE_API_KEY. The deterministic engine (engine_offline.py) needs neither and is
what the test suite and the fallback CLI mode use.
"""

from __future__ import annotations
import os
import sys
from pathlib import Path

# IMPORTANT: `adk run agent` imports agent/agent.py -> this module BEFORE it
# loads agent/.env itself (confirmed by reading ADK 2.3.0's cli.py: AgentLoader
# runs at line 296, load_dotenv_for_agent at line 309 -- agent loading comes
# FIRST). So this module must load its own .env, here, or LEDGER_MODEL will
# silently fall back to the hardcoded default no matter what's in the file.
#
# This is intentionally LOUD on failure (prints to stderr) rather than silently
# swallowing an ImportError, because a silent fallback here is exactly what
# caused this to misbehave during development -- worth keeping visible.
_ENV_CANDIDATES = [
    Path(__file__).resolve().parent.parent / "agent" / ".env",
    Path(__file__).resolve().parent.parent / ".env",
    Path.cwd() / "agent" / ".env",   # in case __file__ resolution is unusual
    Path.cwd() / ".env",
]
try:
    from dotenv import load_dotenv
    _loaded_any = False
    for _p in _ENV_CANDIDATES:
        if _p.exists() and load_dotenv(_p, override=False):
            _loaded_any = True
            print(f"[ledger.agents] loaded env from {_p}", file=sys.stderr)
    if not _loaded_any:
        print(
            f"[ledger.agents] WARNING: no .env found in any of {_ENV_CANDIDATES}; "
            "using hardcoded defaults / whatever is already in os.environ",
            file=sys.stderr,
        )
except ImportError:
    print(
        "[ledger.agents] WARNING: python-dotenv not installed -- "
        "run: pip install python-dotenv",
        file=sys.stderr,
    )

from . import finance_store, security

MODEL = os.getenv("LEDGER_MODEL", "gemini-2.0-flash")
print(f"[ledger.agents] MODEL resolved to: {MODEL}", file=sys.stderr)


# --- tool wrappers (each enforces least-privilege for its calling agent) ----
def policy_lookup(category: str = "") -> str:
    """Policy agent's only tool: read company policy."""
    security.assert_allowed("policy", "get_policy")
    return finance_store.load_policy()


def transaction_lookup(vendor: str = "", amount: float = 0.0) -> list[dict]:
    """Anomaly agent's only tool: read transaction history (redacted)."""
    security.assert_allowed("anomaly", "search_transactions")
    rows = finance_store.search_transactions(vendor=vendor or None,
                                             amount=amount or None)
    return security.redact(rows)


def write_decision(item_id: str, decision: str, rationale: str) -> dict:
    """Decision agent's only tool: write the outcome. Cannot read raw data."""
    security.assert_allowed("decision", "record_decision")
    return finance_store.record_decision(item_id, decision, rationale)


def build_root_agent():
    """
    Construct the multi-agent system. Imported lazily so the rest of the package
    (and the offline engine/tests) works without google-adk installed.
    """
    from google.adk.agents import LlmAgent  # noqa: WPS433 (lazy import on purpose)

    intake = LlmAgent(
        name="intake", model=MODEL,
        description="Normalizes a raw expense/invoice into structured fields.",
        instruction=(
            "Extract amount, currency, vendor, category, date (YYYY-MM-DD), "
            "tax_code, has_receipt, and attendees from the submitted item. "
            "Return clean JSON only. Do not judge the item."
        ),
    )
    policy_agent = LlmAgent(
        name="policy", model=MODEL, tools=[policy_lookup],
        description="Checks the item against company policy and cites clauses.",
        instruction=(
            "Call policy_lookup, then for each relevant rule state pass/fail and "
            "quote the exact clause it relies on. Never invent policy."
        ),
    )
    anomaly_agent = LlmAgent(
        name="anomaly", model=MODEL, tools=[transaction_lookup],
        description="Finds duplicates, split transactions, and spend outliers.",
        instruction=(
            "Call transaction_lookup for this vendor/amount. Flag exact or near "
            "duplicates and unusual spend. Report matches with their invoice_no."
        ),
    )
    decision_agent = LlmAgent(
        name="decision", model=MODEL, tools=[write_decision],
        description="Makes the final approve/reject/escalate decision.",
        instruction=(
            "Combine the policy and anomaly findings. Decide APPROVE, REJECT, or "
            "ROUTE_TO_HUMAN. You MUST output ROUTE_TO_HUMAN for any item flagged as "
            "value-gated by the orchestrator, regardless of other findings. Always "
            "give a one-paragraph rationale citing the clause/duplicate, then call "
            "write_decision."
        ),
    )

    orchestrator = LlmAgent(
        name="orchestrator", model=MODEL,
        description="Runs the compliance workflow over an expense/invoice item.",
        instruction=(
            "Workflow: (1) intake -> structured item; (2) IF amount >= the value "
            f"threshold ({security.HIGH_VALUE_THRESHOLD}), mark it value-gated; "
            "(3) policy; (4) anomaly; (5) decision. Return the final decision + "
            "rationale + cited evidence."
        ),
        sub_agents=[intake, policy_agent, anomaly_agent, decision_agent],
    )
    return orchestrator


# ADK's `adk run` / `adk web` look for a module-level `root_agent`. Build lazily
# so importing this module never crashes when google-adk isn't installed.
try:  # pragma: no cover - depends on optional dependency
    root_agent = build_root_agent()
except Exception:  # noqa: BLE001
    root_agent = None
