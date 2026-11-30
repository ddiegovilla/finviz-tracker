import pytest

from scripts.check_static_site import validate_published_scan


@pytest.fixture
def overview():
    return {
        "latest_attempt": {"status": "complete"},
        "snapshot": {
            "run": {"run_date": "2026-11-30", "status": "complete", "filter_count": 1},
            "filters": [{"status": "success", "ticker_count": 0}],
        },
    }


def test_successful_empty_filter_is_healthy(overview):
    validate_published_scan(overview, "2026-11-30")


def test_month_old_results_are_not_a_healthy_deployment(overview):
    overview["snapshot"]["run"]["run_date"] = "2026-10-26"
    with pytest.raises(AssertionError, match="Stale"):
        validate_published_scan(overview, "2026-11-30")


def test_latest_failed_attempt_cannot_hide_behind_earlier_complete_scan(overview):
    overview["latest_attempt"]["status"] = "failed"
    with pytest.raises(AssertionError, match="Latest scan attempt failed"):
        validate_published_scan(overview, "2026-11-30")


def test_failed_filter_cannot_pass_even_if_run_claims_complete(overview):
    overview["snapshot"]["filters"][0]["status"] = "failed"
    with pytest.raises(AssertionError, match="Some Finviz filters failed"):
        validate_published_scan(overview, "2026-11-30")
