# Free web deployment with GitHub Pages

The web version uses the same dashboard and scan logic as the desktop app. Dot coordinates collection and recovery in Codex Cloud. Verified observations are appended to `web-data/finviz_history.db`, and a manually dispatched GitHub Action exports the browser data bundle and publishes it to GitHub Pages. Visitors receive the newest deployment without reinstalling an app.

## One-time setup

1. Create a **public** GitHub repository and upload this project. Do not add account passwords, API keys, or other secrets.
2. In the repository, open **Settings → Pages**. Under **Build and deployment**, choose **GitHub Actions** as the source.
3. Open **Actions → Scan and publish website → Run workflow** for the first scan and deployment.
4. When the workflow finishes, its deployment step shows the public `github.io` address. Share that address with the other users.

Dot now owns the daily checks at 07:00, 09:00, 11:00, 13:00 and 15:00 in `America/Monterrey`, using Finviz Tracker Cloud. The independent GitHub daily schedule has been removed to avoid duplicate or blocked scans. This workflow remains enabled for manual dispatch by cloud maintenance to publish verified history with `skip_scan=true`.

## Important behavior

- GitHub Pages is public on the free plan. The published ticker/filter results and the public repository can be viewed by anyone with the URL.
- GitHub Pages is static; it cannot run Python, contact Finviz, or open SQLite when somebody visits. The GitHub Action performs those jobs before publishing.
- The workflow makes up to three bounded scan attempts. If Finviz remains unavailable, the website preserves the honest partial-scan warning instead of treating missing filters as zero.
- Scheduled runs first inspect the latest saved attempt. If today's seven-filter scan is already complete, they publish that verified history without a redundant Finviz request. This prevents a later HTTP 403 from a GitHub runner from marking an otherwise healthy day as failed. Manual runs still collect fresh data unless `skip_scan=true` is selected.
- The Latest view opens the newest date with a complete or partial saved scan. If newer attempts failed, it shows the saved date and a warning. Selecting a failed date explicitly still shows that no snapshot is available for that date.
- Refresh data and automatic refresh fetch the published data again, so an open page can receive a new deployment.
- Each successful workflow commits only the SQLite history database. Generated debug pages and the deployable `site/` directory are not committed.
- For an immediate update, use **Actions → Scan and publish website → Run workflow**. No visitor needs to reinstall anything.
- Every run executes the Python and frontend tests and opens the dashboard in Chromium before publication. After deployment it verifies the real URL, search, ticker history, sorting, refresh, mobile overflow, today's complete scan and the expected run ID. Exhausted scan retries fail the workflow even when older saved results remain available. Failure diagnostics are kept for seven days. Deployment uses the exact ID returned by the upload step, avoiding GitHub's inconsistent artifact-listing service.
- Transient Pages deployment failures retry the same verified artifact up to three times. Content failures and cancellations still fail immediately.

## Daily checks and Codex repairs on this Mac

`scripts/daily_maintenance.py` runs a real seven-filter scan in an isolated copy of the history and tests the local app in Chrome. After those checks pass, it appends the verified snapshot to the latest shared history, preserving existing runs, commits only the database, and publishes with the workflow's `skip_scan=true` input. This recovers daily updates when Finviz rejects GitHub-hosted runners with HTTP 403. It waits for publication and checks the real URL. It uses a process lock to prevent overlapping runs. A failed check starts one Codex CLI repair attempt using automatic approval review and existing permission boundaries, then reruns the checks. It does not replace desktop history. Pulling and automatic publication require a clean checkout so local work remains intact.

Install or update the daily 7:00 AM local-time task with:

```bash
.venv/bin/python scripts/install_daily_maintenance.py
```

The LaunchAgent is `local.finviz.daily-maintenance`. The Mac must be on, the user must be logged in, and Codex CLI must remain authenticated. macOS runs a missed calendar task after sleep when it wakes; a powered-off Mac cannot perform repairs. The GitHub daily scan and browser verification run independently of this Mac. Repairs requiring unavailable permissions are reported instead of bypassing those permissions.

The installed task also runs at login and every hour with `--if-needed`. Before 07:00 it waits for the normal collection time. After 07:00 it checks the live, uncached data and exercises the website in Chrome. Healthy days do not trigger another scan or agent. Missing/stale data, a failed attempt after an earlier complete scan, or persistent browser errors trigger full maintenance, publication and one Codex repair attempt if needed. Live browser verification retries transient failures three times. No unattended process can guarantee repair of every external outage or permission failure.

Inspect `data/daily-health/verification.json`, `latest.log`, `repair-report.txt` and `scheduler-error.log` for results. Test without publishing or starting a repair agent using `.venv/bin/python scripts/daily_maintenance.py --check-only`. Unload the task with `launchctl bootout gui/$(id -u)/local.finviz.daily-maintenance`.

Healthy hourly checks write `data/daily-health/monitor.json` and `monitor.log`; full recovery writes `verification.json`. The last completed recovery report can therefore predate the latest healthy monitor check.

## Optional Dot supervision

Cloud acquisition, publication and a new-task browser check have now passed, and Dot reported the saved schedule. See [migration evidence and cloud configuration](CLOUD_SETUP.md). The local LaunchAgent is a legacy fallback and should stay disabled after this migration; its scripts and installer remain available for explicit manual recovery. Repository files alone do not create a Dot schedule.

## Preview the static website locally

```bash
.venv/bin/python -m src.static_site --db data/finviz_history.db --output site
.venv/bin/python -m http.server 8766 --directory site
```

Then open `http://127.0.0.1:8766`. Do not open `site/index.html` directly because browsers restrict module scripts loaded from `file://` URLs.

With the optional browser-test dependencies installed, verify the generated site with:

```bash
.venv/bin/python scripts/check_static_site.py
```
