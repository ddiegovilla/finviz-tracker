from datetime import datetime
from unittest.mock import Mock

import pytest
import requests

from scripts import daily_maintenance as maintenance
from scripts.publish_local_scan import append_snapshot
from scripts.scheduled_scan import current_scan_complete
from src.config import load_filters
from src.storage import Storage
from test_publish_local_scan import local_snapshot


NOW = datetime.fromisoformat("2026-11-30T16:00:00-06:00")


def test_schedule_keeps_complete_daily_scan_but_retries_after_new_failure(tmp_path):
    database = tmp_path / "history.db"
    append_snapshot(database, local_snapshot())
    assert current_scan_complete(database, NOW)
    assert not current_scan_complete(database, NOW.replace(day=29))
    storage = Storage(database)
    failed = storage.start_run(load_filters(), NOW, "America/Monterrey")
    storage.finish_run(failed, NOW)
    storage.close()
    assert not current_scan_complete(database, NOW)


@pytest.mark.parametrize("status,day,expected", [
    ("complete", "2026-11-30", False),
    ("failed", "2026-11-30", True),
    ("complete", "2026-11-29", True),
])
def test_monitor_recovers_stale_data_and_failure_after_morning_success(monkeypatch, status, day, expected):
    response = Mock()
    response.json.return_value = {"latest_date": day, "overviews": {day: {
        "latest_attempt": {"status": status},
        "snapshot": {"run": {"run_date": day, "status": "complete", "filter_count": 7},
                     "filters": [{"status": "success"}] * 7},
    }}}
    monkeypatch.setattr(maintenance.requests, "get", Mock(return_value=response))
    assert maintenance.maintenance_needed(NOW) is expected


def test_monitor_recovers_network_failure_but_waits_until_daily_collection(monkeypatch):
    fetch = Mock(side_effect=requests.ConnectionError("offline"))
    monkeypatch.setattr(maintenance.requests, "get", fetch)
    assert not maintenance.maintenance_needed(NOW.replace(hour=6))
    fetch.assert_not_called()
    assert maintenance.maintenance_needed(NOW)


def test_live_verification_retries_transient_browser_failure(monkeypatch):
    command = Mock(side_effect=[maintenance.subprocess.CalledProcessError(1, "browser"), None])
    monkeypatch.setattr(maintenance, "command", command)
    monkeypatch.setattr(maintenance.time, "sleep", Mock())
    maintenance.verify_live(Mock())
    assert command.call_count == 2
