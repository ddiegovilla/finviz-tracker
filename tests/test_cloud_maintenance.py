from unittest.mock import Mock
import json

import pytest

from scripts import cloud_maintenance as cloud


def test_healthy_cloud_check_exercises_browser_without_rescanning_or_publishing(monkeypatch):
    monkeypatch.setattr(cloud.maintenance, "maintenance_needed", Mock(return_value=False))
    verify = Mock()
    scan = Mock()
    monkeypatch.setattr(cloud.maintenance, "verify_live", verify)
    monkeypatch.setattr(cloud.maintenance, "check", scan)
    log = Mock()
    assert cloud.check_cloud(log, publish=True, if_needed=True) == "healthy"
    verify.assert_called_once_with(log)
    scan.assert_not_called()


@pytest.mark.parametrize("branch,dirty", [("task/fix", b""), ("main", b" M src/parser.py"), ("", b"")])
def test_cloud_publication_preserves_task_branch_and_uncommitted_work(monkeypatch, branch, dirty):
    monkeypatch.setattr(cloud.subprocess, "check_output", Mock(side_effect=[branch, dirty]))
    scan = Mock()
    monkeypatch.setattr(cloud.maintenance, "check", scan)
    with pytest.raises(RuntimeError, match="clean dedicated main"):
        cloud.check_cloud(Mock(), publish=True)
    scan.assert_not_called()


def test_cloud_recovery_publishes_only_through_verified_pipeline(monkeypatch):
    monkeypatch.setattr(cloud.maintenance, "maintenance_needed", Mock(return_value=True))
    monkeypatch.setattr(cloud.subprocess, "check_output", Mock(side_effect=["main", b""]))
    scan = Mock()
    monkeypatch.setattr(cloud.maintenance, "check", scan)
    log = Mock()
    assert cloud.check_cloud(log, publish=True, if_needed=True) == "recovered"
    scan.assert_called_once_with(log, publish=True)


def test_failed_pipeline_is_never_reported_as_success(monkeypatch):
    monkeypatch.setattr(cloud.maintenance, "check", Mock(side_effect=RuntimeError("HTTP 403")))
    with pytest.raises(RuntimeError, match="HTTP 403"):
        cloud.check_cloud(Mock())


def test_fresh_cloud_checkout_prepares_storage_and_reports_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(cloud, "ROOT", tmp_path)
    pipeline_output = tmp_path / "data/daily-health"
    monkeypatch.setattr(cloud.maintenance, "OUTPUT", pipeline_output)
    monkeypatch.setattr(cloud.sys, "argv", ["cloud_maintenance.py"])

    def refused(log, **kwargs):
        assert pipeline_output.is_dir(), "A fresh cloud checkout must have a directory for the isolated database"
        raise RuntimeError("Finviz refused cloud access: HTTP 403")

    monkeypatch.setattr(cloud, "check_cloud", refused)
    assert cloud.main() == 1
    report = json.loads((tmp_path / "data/cloud-health/verification.json").read_text())
    assert report["passed"] is False
    assert "HTTP 403" in report["error"]
    assert report["repair_agent_started"] is False
