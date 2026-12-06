"""Avoid replacing a healthy daily collection with a redundant cloud attempt."""

import argparse
from datetime import datetime
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.dashboard_data import DashboardData
from scripts.check_static_site import validate_published_scan


def current_scan_complete(database, now=None):
    if not database.is_file():
        return False
    reader = DashboardData(database)
    try:
        overview = reader.overview()
        now = now or datetime.now(ZoneInfo(overview["timezone"]))
        try:
            validate_published_scan(overview, now.date().isoformat())
        except AssertionError:
            return False
        return True
    finally:
        reader.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    print("true" if current_scan_complete(args.db) else "false")
