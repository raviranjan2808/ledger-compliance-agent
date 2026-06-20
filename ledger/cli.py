"""
cli.py
------
Entry point. Submit an item (JSON file) and get a decision.

    python -m ledger.cli sample_items/invoice_duplicate.json            # offline engine (no key)
    python -m ledger.cli sample_items/invoice_clean.json --engine adk   # LLM agents (needs key)

The offline engine always runs and is what you record for the demo if the
live agents aren't set up. --engine adk uses the ADK multi-agent system.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

from . import engine_offline, finance_store, security


def _run_adk(item: dict) -> dict:
    from .agents import build_root_agent  # lazy: only needed for this mode
    agent = build_root_agent()
    # ADK invocation differs slightly by version; see README for `adk run`.
    raise SystemExit(
        "ADK mode is wired in agents.py (root_agent). Run it with the ADK CLI:\n"
        "    adk run ledger.agents\n"
        "or import build_root_agent() into your ADK Runner. Requires GOOGLE_API_KEY."
    )


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Ledger compliance agent")
    p.add_argument("item", help="path to a JSON item (expense/invoice)")
    p.add_argument("--engine", choices=["offline", "adk"], default="offline")
    args = p.parse_args(argv)

    finance_store.init_db()  # ensure synthetic data exists
    item = json.loads(Path(args.item).read_text())

    if args.engine == "adk":
        result = _run_adk(item)
    else:
        result = engine_offline.decide(item)

    # Never log the raw item; redact first (security control 1).
    print("INPUT  :", json.dumps(security.redact(item)))
    print("DECISION:", result["decision"])
    print("WHY     :", result["rationale"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
