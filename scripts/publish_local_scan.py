"""Append a verified local snapshot to shared history and publish without rescanning."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.config import load_filters
from src.models import Stock
from src.storage import Storage


def append_snapshot(database, snapshot):
    definitions = load_filters()
    run = snapshot["run"]
    if run["status"] != "complete" or run["filter_count"] != len(definitions):
        raise ValueError("Only complete scans may be published")
    expected = [(item.name, item.url) for item in definitions]
    actual = [(item["filter_name"], item["url"]) for item in snapshot["filters"]]
    if actual != expected or any(item["status"] != "success" for item in snapshot["filters"]):
        raise ValueError("Snapshot does not contain the configured successful filters")
    rows = {}
    for definition, result in zip(definitions, snapshot["filters"]):
        rows[definition.name] = [Stock(**{key: item[key] for key in ("ticker", "company", "sector", "industry")})
                                 for item in snapshot["stocks"] if definition.name in item["matched_filters"]]
        if len(rows[definition.name]) != result["ticker_count"]:
            raise ValueError("Snapshot filter counts do not match its observations")
    storage = Storage(database)
    try:
        run_id = storage.start_run(definitions, datetime.fromisoformat(run["run_timestamp"]), run["timezone"])
        for name, stocks in rows.items():
            storage.save_filter(run_id, name, stocks)
        saved = storage.finish_run(run_id, datetime.fromisoformat(run["finished_timestamp"]))
        assert saved["run"]["status"] == "complete"
        return run_id
    finally:
        storage.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    snapshot = json.loads(args.snapshot.read_text())
    run = snapshot["run"]
    if run["run_date"] != datetime.now(ZoneInfo(run["timezone"])).date().isoformat():
        raise ValueError("Only today's real scan may be published")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        raise RuntimeError("Preserving local changes: automatic publication needs a clean checkout")
    subprocess.run(["git", "pull", "--rebase"], cwd=ROOT, check=True)
    run_id = append_snapshot(ROOT / "web-data/finviz_history.db", snapshot)
    for command in (
        ["git", "add", "web-data/finviz_history.db"],
        ["git", "commit", "-m", f"Publish verified local Finviz scan {run_id}"],
        ["git", "push", "origin", "main"],
        ["gh", "workflow", "run", "publish-web.yml", "--ref", "main", "-f", "skip_scan=true"],
    ):
        subprocess.run(command, cwd=ROOT, check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    matches = []
    for attempt in range(5):
        result = subprocess.check_output(
            ["gh", "run", "list", "--workflow", "publish-web.yml", "--event", "workflow_dispatch", "--limit", "10", "--json", "databaseId,headSha"], cwd=ROOT,
        )
        matches = [item for item in json.loads(result) if item["headSha"] == commit]
        if matches:
            break
        time.sleep(2)
    if not matches:
        raise RuntimeError("Publication requested but the workflow has not appeared yet; check GitHub Actions")
    subprocess.run(["gh", "run", "watch", str(matches[0]["databaseId"]), "--exit-status", "--interval", "15"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
