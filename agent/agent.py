"""
agent/agent.py
--------------
This file exists ONLY to satisfy ADK's CLI convention for `adk run`:

    adk run agent

expects a FOLDER (here, `agent/`) containing a module that defines a
module-level `root_agent`. ADK uses the folder name as the app name and
loads `.env` from inside this folder automatically.

All real logic lives in the `ledger` package (../ledger/agents.py) which is
unit-tested and works without ADK installed. This file just re-exports the
constructed agent so `adk run agent` can find it.
"""

from __future__ import annotations
import sys
from pathlib import Path

# Make the project root (parent of this folder) importable so `from ledger
# import ...` works regardless of where `adk run` is invoked from.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from ledger.agents import build_root_agent  # noqa: E402

root_agent = build_root_agent()
