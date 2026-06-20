"""
finance_store.py
----------------
The data backend that sits BEHIND the MCP server. The agents never import this
module directly -- they reach it only through MCP tools. That indirection is what
lets you swap this SQLite stand-in for a real ERP without touching agent logic.

Holds:
- a SQLite transactions table (stands in for an ERP / AP ledger), and
- the company policy document (markdown).

All data here is SYNTHETIC. No real PII.
"""

from __future__ import annotations
import os
import sqlite3
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("LEDGER_DB", _ROOT / "data" / "ledger.db"))
POLICY_PATH = _ROOT / "data" / "policy.md"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def load_policy() -> str:
    """Return the full policy document text (read by the policy agent)."""
    return POLICY_PATH.read_text(encoding="utf-8")


def search_transactions(vendor: str | None = None,
                        amount: float | None = None,
                        date_from: str | None = None,
                        date_to: str | None = None) -> list[dict]:
    """
    Return historical transactions matching the given filters. Used by the
    anomaly agent to detect duplicates and outliers. Amount is matched within
    a small tolerance so near-identical re-bills are caught.
    """
    clauses, params = [], []
    if vendor:
        clauses.append("LOWER(vendor) = LOWER(?)")
        params.append(vendor)
    if amount is not None:
        clauses.append("ABS(amount - ?) <= 0.01")
        params.append(amount)
    if date_from:
        clauses.append("date >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("date <= ?")
        params.append(date_to)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT id, vendor, amount, date, category, invoice_no FROM transactions {where} ORDER BY date DESC"
    with _connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def record_decision(item_id: str, decision: str, rationale: str) -> dict:
    """Persist the final outcome + its justification. Used by the decision agent."""
    with _connect() as conn:
        conn.execute(
            "INSERT INTO decisions (item_id, decision, rationale) VALUES (?, ?, ?)",
            (item_id, decision, rationale),
        )
        conn.commit()
    return {"item_id": item_id, "decision": decision, "recorded": True}


def init_db() -> None:
    """Create tables and seed synthetic transactions. Idempotent."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.executescript(
            """
            DROP TABLE IF EXISTS transactions;
            DROP TABLE IF EXISTS decisions;
            CREATE TABLE transactions (
                id INTEGER PRIMARY KEY,
                vendor TEXT, amount REAL, date TEXT,
                category TEXT, invoice_no TEXT
            );
            CREATE TABLE decisions (
                id INTEGER PRIMARY KEY,
                item_id TEXT, decision TEXT, rationale TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        seed = [
            # vendor, amount, date, category, invoice_no
            ("Acme Supplies", 1200.00, "2026-04-12", "office_supplies", "ACM-1187"),
            ("Acme Supplies", 940.00, "2026-05-03", "office_supplies", "ACM-1203"),
            # This one is the match for our 'duplicate' sample item:
            ("Globex Cloud", 4300.00, "2026-05-20", "software", "GLX-5521"),
            ("Northwind Travel", 6800.00, "2026-05-28", "travel", "NWT-3092"),
            ("Initech Catering", 220.00, "2026-06-01", "meals", "INI-0455"),
        ]
        conn.executemany(
            "INSERT INTO transactions (vendor, amount, date, category, invoice_no) "
            "VALUES (?, ?, ?, ?, ?)", seed,
        )
        conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"Seeded {DB_PATH} with synthetic transactions.")
