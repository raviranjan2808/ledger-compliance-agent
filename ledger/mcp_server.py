"""
mcp_server.py
-------------
The MCP (Model Context Protocol) server: the tool boundary between the agents
and the data. It exposes exactly three tools and nothing else:

    get_policy(category)              -> relevant policy text
    search_transactions(...)          -> historical transactions (dup/anomaly)
    record_decision(item_id, ...)     -> write back the outcome

The agents reach data ONLY through these tools. To point Ledger at a real
finance stack, you change finance_store.py (or the tool bodies) -- the agents
and this interface stay the same.

Run as a standalone MCP server:   python -m ledger.mcp_server
(uses stdio transport, which ADK's MCPToolset / any MCP client can connect to.)
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import finance_store, security

mcp = FastMCP("finance-context")


@mcp.tool()
def get_policy(category: str = "") -> str:
    """Return company expense/AP policy. Optionally filtered by a category keyword."""
    text = finance_store.load_policy()
    if not category:
        return text
    # naive section filter; the policy agent gets the relevant slice + full doc.
    lines = [ln for ln in text.splitlines() if category.lower() in ln.lower()]
    return ("Relevant lines:\n" + "\n".join(lines) + "\n\n---\n" + text) if lines else text


@mcp.tool()
def search_transactions(vendor: str = "", amount: float | None = None,
                        date_from: str = "", date_to: str = "") -> list[dict]:
    """Return historical transactions matching the filters (for duplicate/anomaly checks)."""
    rows = finance_store.search_transactions(
        vendor=vendor or None, amount=amount,
        date_from=date_from or None, date_to=date_to or None,
    )
    # Defense in depth: redact before the data ever reaches a model prompt.
    return security.redact(rows)


@mcp.tool()
def record_decision(item_id: str, decision: str, rationale: str) -> dict:
    """Persist the final decision and its rationale."""
    return finance_store.record_decision(item_id, decision, rationale)


if __name__ == "__main__":
    mcp.run()  # stdio transport
