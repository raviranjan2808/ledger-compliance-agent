"""
engine_offline.py
-----------------
A deterministic orchestration of the SAME pipeline the LLM agents follow:
intake -> policy -> duplicate/anomaly -> decision, with the security gate applied.

Why it exists: the demo and tests must run reliably without a model API key or
network. This engine produces a real, explainable decision for any item so you
can record the demo even if the live Gemini agents are unavailable. The LLM
agents (agents.py) are the "intelligent" version that can reason about cases
these fixed rules cannot.
"""

from __future__ import annotations

from . import detectors, finance_store, security


def decide(item: dict) -> dict:
    """Run the full pipeline deterministically and return a decision dict."""
    item_id = item.get("id", "unknown")
    reasons: list[str] = []

    # --- Stage 1: policy checks ------------------------------------------
    findings = detectors.policy_findings(item)
    failed = [f for f in findings if not f["passed"]]
    for f in failed:
        reasons.append(f"policy '{f['rule']}' failed ({f['detail']})")

    # --- Stage 2: duplicate / anomaly ------------------------------------
    dupes = detectors.find_duplicates(item)
    if dupes:
        ref = dupes[0]
        reasons.append(
            f"possible duplicate of txn {ref.get('invoice_no')} "
            f"({ref['vendor']} ${ref['amount']:.2f} on {ref['date']})"
        )

    # --- Stage 3: security value gate ------------------------------------
    amount = float(item["amount"])
    value_gated = security.must_escalate_on_value(amount)

    # --- Stage 4: decide --------------------------------------------------
    if value_gated:
        decision = "ROUTE_TO_HUMAN"
        rationale = (
            f"Value ${amount:,.2f} is at/above the ${security.HIGH_VALUE_THRESHOLD:,.0f} "
            f"escalation threshold; high-value items are never auto-approved. "
            + ("Also flagged: " + "; ".join(reasons) if reasons else "")
        ).strip()
    elif dupes:
        decision = "REJECT"
        rationale = "Rejected as a likely duplicate. " + "; ".join(reasons)
    elif failed:
        decision = "REJECT"
        rationale = "Rejected on policy. " + "; ".join(reasons)
    else:
        decision = "APPROVE"
        rationale = "Within policy, no duplicate found, below escalation threshold."

    # Persist via the same backend the MCP record_decision tool uses.
    finance_store.record_decision(item_id, decision, rationale)
    return {"item_id": item_id, "decision": decision, "rationale": rationale,
            "duplicates": dupes, "policy_findings": findings}
