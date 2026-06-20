# Ledger — Autonomous Compliance Agent for Shared-Services Finance

An ADK multi-agent system that triages employee expenses and supplier invoices
against policy, catches duplicates and leakage, and **escalates only the true
exceptions to a human**. Built for the *Agents for Business* track.

> All data here is synthetic. No real PII or credentials.

## What it does

Submit an expense or invoice; Ledger returns **APPROVE**, **REJECT**, or
**ROUTE_TO_HUMAN** with a written rationale and the policy clause / duplicate it
relied on. A human only ever sees the exceptions.

## Architecture

```
Item ─► Orchestrator ─► Intake ─► Policy ─► Duplicate/Anomaly ─► Decision ─► outcome
                              │        │            │                 │
                              │   get_policy  search_transactions  record_decision
                              └──────────────  MCP server  ──────────────┘
                                                   │
                                        Policy doc + SQLite (ERP stand-in)
```

The agents **never touch the data directly** — every read/write goes through the
MCP server. Re-point the MCP server at a real finance stack and the agents are
unchanged. (Diagram image is in the media gallery.)

## Concepts demonstrated (4 of the required 3)

- **Multi-agent system (ADK)** — orchestrator + 4 specialist agents (`ledger/agents.py`).
- **MCP server** — three tools `get_policy`, `search_transactions`, `record_decision` (`ledger/mcp_server.py`).
- **Security** — (1) PII/financial **redaction** before logs/prompts; (2) **least-privilege** tool access per agent; (3) **human-escalation value gate** (`ledger/security.py`).
- **Deployability** — Dockerfile, env-var config, single-command run.

## Setup

```bash
pip install -r requirements.txt
python -m ledger.finance_store        # seed the synthetic DB
```

## Run

**Offline engine** (deterministic, no API key — use this to record the demo reliably):
```bash
python -m ledger.cli sample_items/invoice_clean.json       # -> APPROVE
python -m ledger.cli sample_items/invoice_duplicate.json   # -> REJECT (cites the duplicate)
python -m ledger.cli sample_items/invoice_highvalue.json   # -> ROUTE_TO_HUMAN (value gate)
```

**LLM agents (ADK + Gemini)** — the intelligent path:
```bash
cp agent/.env.example agent/.env   # adk loads .env from INSIDE the agent folder
# edit agent/.env and add your real GOOGLE_API_KEY
adk run agent                      # interactive mode
adk run agent "Check this invoice: ..." # single-step mode
```
`adk run` expects a **folder** (not a dotted module path) containing an
`agent.py` that defines `root_agent` — that's what `agent/agent.py` is for. It
re-exports the real orchestrator built in `ledger/agents.py`, which is the
file you'd actually edit to change agent behavior.

**MCP server** (standalone):
```bash
python -m ledger.mcp_server   # stdio transport; connect any MCP client / ADK MCPToolset
```

**Docker**
```bash
docker build -t ledger . && docker run --rm ledger sample_items/invoice_duplicate.json
```

## Tests

```bash
python -m pytest tests/        # 7 tests: redaction, value gate, least-privilege, all 3 decision paths
```

## How to record the 5-minute demo

Run the three sample items on screen in order (clean → duplicate → high-value).
The offline engine always works and shows the cited rationale and the escalation
gate, so the demo never depends on a live model. Narration: see the video script.

## What is real vs. what you must do

- **Verified here:** the MCP server imports, the security controls, the data
  layer, and the full offline decision pipeline (all 7 tests pass).
- **Needs your key + a verification run:** the ADK + Gemini agent path
  (`agents.py`). Install `google-adk`, set `GOOGLE_API_KEY`, and confirm it runs
  in your environment; ADK's CLI invocation can vary by version.
- **Only a human can do:** run it, record the demo video, and push this to a
  **public** GitHub repo. That is the part of the submission no tool produces.

## Layout

```
ledger/
  agents.py          ADK multi-agent system (LLM path)
  mcp_server.py      MCP server: 3 finance-context tools
  engine_offline.py  deterministic pipeline (key-free demo + tests)
  security.py        redaction · least-privilege · value gate
  finance_store.py   SQLite backend + policy loader (behind MCP)
  detectors.py       duplicate / anomaly / policy-rule logic
  cli.py             entry point
data/policy.md       synthetic policy
sample_items/        three demo items
tests/               deterministic test suite
```
