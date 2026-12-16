"""Run the app with fixture data so CI can scan every page for accessibility.

The building pages normally call NYC Open Data. This swaps in the test fixtures
and pins "today" so the overdue states always render. Not for production.

Usage: python scripts/a11y_server.py [port]
"""

import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(ROOT))

os.environ["SENTRY_DSN"] = ""
# Any DATABASE_URL turns the alerts form on, so it gets scanned too.
os.environ.setdefault("DATABASE_URL", "sqlite://")

import uvicorn  # noqa: E402

from app.data import hpd_client, nyc311_client  # noqa: E402
from app.main import app  # noqa: E402
from app.rules import overdue  # noqa: E402


class _FixedDate(date):
    @classmethod
    def today(cls):
        return date(2026, 11, 2)


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


async def _violations(bin_, limit=500):
    return hpd_client.parse_violations(_load("hpd_violations.json"))


async def _complaints(bbl, days=365, limit=200):
    return nyc311_client.parse_complaints(_load("nyc311_complaints.json"))


overdue.date = _FixedDate
hpd_client.get_open_violations = _violations
nyc311_client.get_recent_complaints = _complaints

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
