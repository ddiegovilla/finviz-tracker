"""Browser smoke test for a generated GitHub Pages dashboard."""

import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

def validate_published_scan(overview, today):
    snapshot = overview["snapshot"]
    assert snapshot is not None, "No published scan is available"
    run = snapshot["run"]
    assert run["run_date"] == today, f"Stale published scan: {run['run_date']}, expected {today}"
    assert run["status"] == "complete", f"Incomplete scan: {run['status']}"
    assert overview["latest_attempt"]["status"] == "complete", "Latest scan attempt failed"
    assert len(snapshot["filters"]) == run["filter_count"]
    assert all(item["status"] == "success" for item in snapshot["filters"]), "Some Finviz filters failed"


def main() -> None:
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8766")
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    cloud_chrome = Path(__file__).resolve().parent.parent / "data/cloud-chromium/chromium"
    if cloud_chrome.is_file():
        chrome = cloud_chrome
    parser.add_argument("--chrome", default=str(chrome) if chrome.exists() else None)
    parser.add_argument("--require-current", action="store_true", help="Require today's complete scan and a successful latest attempt")
    parser.add_argument("--expected-run-id", type=int, help="Require the deployment to contain this scan")
    parser.add_argument("--output", type=Path, default=Path("data/static-review"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chrome)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url, timeout=60000)
        page.locator(".metrics").wait_for()
        assert page.locator('meta[name="finviz-data-mode"]').get_attribute("content") == "static"
        stocks = int(page.locator(".metric-value").first.inner_text())
        assert page.locator("footer > span:last-child").inner_text() == "Published scans · Updates appear automatically"
        page.get_by_role("link", name="Screener", exact=True).click()
        ticker = None
        if stocks:
            page.locator("#stock-rows tr").first.wait_for()
            ticker = page.locator("#stock-rows .ticker-link").first.inner_text()
            page.get_by_role("searchbox", name="Search ticker or company").fill(ticker)
            assert int(page.locator("#result-count strong").inner_text()) > 0
            page.get_by_role("button", name=ticker, exact=True).first.click()
            page.locator(".history-table").wait_for()
            assert page.locator(".history-table tbody tr").count() > 0
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Reset filters", exact=True).click()
            page.locator('[data-sort="ticker"]').click()
            tickers = page.locator("#stock-rows .ticker-link").all_inner_texts()
            assert tickers == sorted(tickers)
        else:
            assert page.locator("#table-empty").is_visible()
        # Refresh must download the bundle again, including after a deployment.
        with page.expect_response(lambda response: "site-data.json" in response.url) as refreshed:
            page.get_by_role("button", name="Refresh data").click()
        bundle = refreshed.value.json()
        page.wait_for_function("!document.querySelector('#refresh').disabled")
        overview = bundle["overviews"][bundle["latest_date"]]
        assert stocks == len(overview["snapshot"]["stocks"])
        run = overview["snapshot"]["run"]
        if args.require_current:
            today = datetime.now(ZoneInfo(run["timezone"])).date().isoformat()
            validate_published_scan(overview, today)
        if args.expected_run_id is not None:
            assert run["id"] == args.expected_run_id, f"Deployment has run {run['id']}, expected {args.expected_run_id}"
        failed_dates = [day for day, overview in bundle["overviews"].items() if not overview["snapshot"]]
        if failed_dates:
            page.get_by_role("link", name="Dashboard", exact=True).click()
            page.locator("#scan-date").select_option(failed_dates[0])
            page.get_by_role("heading", name="No published snapshot for this date").wait_for()
            assert page.locator("#dashboard-content code").count() == 0
            page.locator("#scan-date").select_option("")
            page.locator(".metrics").wait_for()
            latest_run = bundle["overviews"][bundle["latest_date"]]["snapshot"]["run"]
            assert page.locator("#app").get_attribute("data-run-id") == str(latest_run["id"])
        page.get_by_role("link", name="Dashboard", exact=True).click()
        page.screenshot(path=str(args.output / "dashboard.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Mobile dashboard overflows"
        page.screenshot(path=str(args.output / "mobile.png"), full_page=True)
        assert not errors, errors
        report = {"passed": True, "stocks": stocks, "ticker_detail": ticker, "run_id": run["id"], "scan_date": run["run_date"], "status": run["status"], "url": args.url}
        (args.output / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report))
        browser.close()


if __name__ == "__main__":
    main()
