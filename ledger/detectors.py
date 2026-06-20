"""
detectors.py
------------
Deterministic checks used by the specialist agents. Keeping the *logic* here
(plain, testable functions) and the *judgment* in the agents means the parts that
must be exact (duplicate matching, thresholds) are verifiable, while the parts that
need interpretation (is this expense reasonable?) are left to the LLM agents.
"""

from __future__ import annotations
from datetime import date, datetime, timedelta

from . import finance_store

# Coded mirror of a few policy.md rules, used by the offline engine and as a
# cross-check for the LLM policy agent. policy.md remains the human-readable source.
RECEIPT_REQUIRED_ABOVE = 200.0     # any item over $200 must have a receipt
MEAL_PER_HEAD_LIMIT = 60.0         # meals: max $60 per attendee
DUPLICATE_WINDOW_DAYS = 90         # look-back window for duplicate detection


def _parse(d: str) -> date:
    return datetime.strptime(d, "%Y-%m-%d").date()


def find_duplicates(item: dict) -> list[dict]:
    """
    Flag prior transactions with the same vendor and (near-)identical amount
    within the look-back window -- the classic double-billing / re-submission case.
    """
    candidates = finance_store.search_transactions(
        vendor=item.get("vendor"), amount=float(item["amount"])
    )
    if not item.get("date"):
        return candidates
    cutoff = _parse(item["date"]) - timedelta(days=DUPLICATE_WINDOW_DAYS)
    return [c for c in candidates if _parse(c["date"]) >= cutoff]


def policy_findings(item: dict) -> list[dict]:
    """
    Return a list of {rule, passed, detail} for the coded policy rules.
    Mirrors policy.md; the LLM policy agent reads policy.md directly and may
    catch nuances these coded rules cannot.
    """
    out: list[dict] = []
    amount = float(item["amount"])
    cat = (item.get("category") or "").lower()

    out.append({
        "rule": "receipt_required",
        "passed": not (amount > RECEIPT_REQUIRED_ABOVE and not item.get("has_receipt")),
        "detail": f"items over ${RECEIPT_REQUIRED_ABOVE:.0f} require a receipt",
    })

    if cat == "meals":
        heads = max(int(item.get("attendees", 1)), 1)
        per_head = amount / heads
        out.append({
            "rule": "meal_per_head_limit",
            "passed": per_head <= MEAL_PER_HEAD_LIMIT,
            "detail": f"${per_head:.2f}/head vs ${MEAL_PER_HEAD_LIMIT:.0f} limit",
        })
    return out
