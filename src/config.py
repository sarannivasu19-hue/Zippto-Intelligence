"""Central configuration and business constants for Zippto Intelligence."""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "zippto_Dataset(Exracted)"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
DOCS_DIR = PROJECT_ROOT / "docs"

# Business definitions from questions.md & cost_sheet.json
LAUNCH_DATE_STR = "2026-09-28"
LAUNCH_TS_IST = "2026-09-28 00:00:00"
WEEK1_START_STR = "2026-08-03"
NIGHT_HOURS = (0, 1, 2, 3)  # 00:00 inclusive to 04:00 exclusive IST

CITY_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

HOUR_BAND_ORDER = [
    "00-03 (Night)",
    "04-07",
    "08-11",
    "12-15",
    "16-19",
    "20-23",
]


def load_cost_sheet(raw_dir: Path = RAW_DIR) -> dict:
    """Load cost_sheet.json from raw data directory."""
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_directories() -> None:
    """Ensure all output directories exist."""
    for d in (PROCESSED_DIR, SQL_DIR, REPORTS_DIR, DOCS_DIR):
        d.mkdir(parents=True, exist_ok=True)
