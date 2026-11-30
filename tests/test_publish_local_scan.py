from datetime import datetime

import pytest

from scripts.publish_local_scan import append_snapshot
from src.config import load_filters
from src.storage import Storage


def local_snapshot():
    definitions = load_filters()
    return {
        "run": {"status": "complete", "filter_count": len(definitions), "timezone": "America/Monterrey",
                "run_timestamp": "2026-11-30T17:15:00-06:00", "finished_timestamp": "2026-11-30T17:16:00-06:00"},
        "filters": [{"filter_name": item.name, "url": item.url, "status": "success", "ticker_count": 1} for item in definitions],
        "stocks": [{"ticker": "TESTA", "company": "Test Company", "sector": "Test Sector", "industry": "Test Industry",
                    "matched_filters": [item.name for item in definitions]}],
    }


def test_local_recovery_appends_without_replacing_failed_or_historical_runs(tmp_path):
    database = tmp_path / "history.db"
    storage = Storage(database)
    timestamp = datetime.fromisoformat("2026-11-29T17:15:00-06:00")
    old_id = storage.start_run(load_filters(), timestamp, "America/Monterrey")
    storage.finish_run(old_id, timestamp)
    original = storage.snapshot(old_id)
    storage.close()
    new_id = append_snapshot(database, local_snapshot())
    storage = Storage(database)
    try:
        assert storage.snapshot(old_id) == original
        saved = storage.snapshot(new_id)
        assert saved["run"]["status"] == "complete"
        assert saved["stocks"][0]["match_count"] == 7
        assert saved["run"]["run_timestamp"] == "2026-11-30T17:15:00-06:00"
    finally:
        storage.close()


@pytest.mark.parametrize("failure", ["partial", "count"])
def test_incomplete_or_inconsistent_scan_is_rejected_before_writing(tmp_path, failure):
    snapshot = local_snapshot()
    if failure == "partial":
        snapshot["filters"][0]["status"] = "failed"
    else:
        snapshot["filters"][0]["ticker_count"] = 2
    database = tmp_path / "history.db"
    with pytest.raises(ValueError):
        append_snapshot(database, snapshot)
    assert not database.exists()
