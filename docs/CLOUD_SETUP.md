# Finviz Tracker in Dot's cloud environment

Status (2026-12-06): the user supplied successful cloud acquisition/publication results (scan 139, workflow 47719694185), a new-task browser verification, and Dot's confirmation of the saved daily schedule at 07:00, 09:00, 11:00, 13:00 and 15:00 America/Monterrey. [Review the saved schedule](https://chatgpt.com/scheduled/automation/6b15f9cf36a08191b508a3e44ba53281). The first scheduled run is due on December 7 at 07:00; that future execution has not yet been observed. The GitHub workflow remains manually dispatchable for publication; its independent daily schedule has been removed.

The published environment provides `data/cloud-chromium/chromium`, a launcher using an instance-specific proxy CA trust store with certificate validation active. Both browser verifiers prefer this launcher when present, then macOS Chrome or managed Playwright Chromium. Keep the launcher's trust initialization in the cloud environment configuration; do not commit instance credentials or disable TLS verification.

Code and shared SQLite history already live at https://github.com/ddiegovilla/finviz-tracker. Keep GitHub Pages as the website. Dot should coordinate checks and Codex repairs in the cloud rather than on the Mac.

## Prepare and publish the environment

1. Connect GitHub to ChatGPT and grant access to `ddiegovilla/finviz-tracker`. Local `gh` authentication does not transfer to the cloud. Confirm repository write and workflow-dispatch access through the product's connection/approval flow; do not copy local tokens.
2. Select **Work in > Cloud > Create environment**, or **Settings > Codex Cloud > Environments > Create environment**. Select the repository, name the environment **Finviz Tracker Cloud**, and keep it private.
3. Ask setup to use Linux, Python 3.12+, Node, Git and GitHub CLI, and run `bash scripts/setup_cloud.sh`. It installs dependencies and Playwright Chromium. Linux system dependency installation may require permission.
4. Allow the registries and browser download hosts needed by setup, plus `finviz.com`, `www.finviz.com`, `github.com`, `api.github.com` and `ddiegovilla.github.io` for operation. Diagnose any additional failed hostname. Network access alone does not authenticate GitHub or guarantee Finviz accepts cloud traffic.
5. Save, **Publish**, then start a new cloud task in the published environment.

Official guides: [cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments), [Dot computers](https://learn.chatgpt.com/docs/dots/computers-and-apps), and [recurring tasks](https://learn.chatgpt.com/docs/dots/tasks-and-memory).

## Prove independence from the Mac

Confirm execution is in Cloud. Run:

```bash
.venv/bin/python -m pytest -q
node --test tests/test_frontend.mjs tests/test_deploy_pages.cjs
.venv/bin/python -m src.main scan --db data/cloud-preflight/finviz_history.db --format json --output data/cloud-preflight/latest-scan.json
```

The scan must exit zero with seven successful filters. An older committed scan is not evidence of cloud acquisition. GitHub runners previously received HTTP 403 from Finviz. If Dot/Codex Cloud is also refused, report that blocker; a schedule cannot fix it. A permitted alternative data source or execution service may need a separate account or cost decision.

Push any code fixes and use a clean dedicated `main` checkout for publication, preserving task changes. Then test full recovery:

```bash
.venv/bin/python scripts/cloud_maintenance.py --publish
```

This runs tests, collects real data into an isolated history copy, checks the API and static dashboards in Chromium, appends the verified scan to shared history, dispatches publication and checks the real URL. GitHub push, dispatch and workflow inspection must work. Reports are in `data/cloud-health/` and pipeline details in `data/daily-health/`. These generated folders are ignored by Git; Dot must summarize the result in its task.

## Schedule and repair

Give Dot `docs/DOT_MONITOR_PROMPT.txt`, naming the published environment. Confirm the saved schedule in **Scheduled**: daily 07:00, 09:00, 11:00, 13:00 and 15:00 America/Monterrey. The platform can delay check starts.

Recurring command:

```bash
.venv/bin/python scripts/cloud_maintenance.py --if-needed --publish
```

Healthy checks test the live browser without rescanning. Unhealthy data triggers collection and publication. The command never starts the Mac's Codex CLI: Dot must delegate repairs to the cloud environment and verify the result. Keep one recovery task active at a time.

Disable the local LaunchAgent only after cloud acquisition, recovery, publication and the saved schedule pass. Disabling it needs access to the Mac; subsequent cloud operation must not use it. Keep earlier saved observations available during failures and report failures honestly.
