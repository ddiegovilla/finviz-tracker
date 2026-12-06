"""Daily real scan + browser checks, with a Codex repair attempt on failure."""

import argparse
import fcntl
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time
from threading import Thread
from datetime import datetime
from zoneinfo import ZoneInfo

import requests


ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".venv/bin/python"
OUTPUT = ROOT / "data/daily-health"
SITE_URL = "https://ddiegovilla.github.io/finviz-tracker/"
sys.path.insert(0, str(ROOT))
from scripts.check_static_site import validate_published_scan


def maintenance_needed(now=None):
    now = now or datetime.now(ZoneInfo("America/Monterrey"))
    # Yesterday's snapshot is expected before the daily collection time.
    if now.hour < 7:
        return False
    try:
        response = requests.get(SITE_URL + "site-data.json", params={"health": now.timestamp()},
                                headers={"Cache-Control": "no-cache"}, timeout=30)
        response.raise_for_status()
        bundle = response.json()
        validate_published_scan(bundle["overviews"][bundle["latest_date"]], now.date().isoformat())
        return False
    except (requests.RequestException, ValueError, KeyError, TypeError, AssertionError):
        return True


def verify_live(log):
    # Pages/CDN updates and browser connections can fail transiently after deploy.
    for attempt in range(3):
        try:
            command([PYTHON, "scripts/check_static_site.py", "--url", SITE_URL,
                     "--require-current", "--output", OUTPUT / "published"], log)
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if attempt == 2:
                raise
            time.sleep(15)


def command(arguments, log, timeout=600):
    print(f"Running: {' '.join(map(str, arguments))}", flush=True)
    log.write(f"\n$ {' '.join(map(str, arguments))}\n")
    log.flush()
    subprocess.run(list(map(str, arguments)), cwd=ROOT, stdout=log, stderr=log, check=True, timeout=timeout)


def browser_check(handler, script, log, *arguments):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            command([PYTHON, script, "--url", f"http://127.0.0.1:{server.server_port}", *arguments], log)
        finally:
            server.shutdown()
            thread.join()


def check(log, publish=False):
    # Pull only when no user changes could be rebased or overwritten.
    if not subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        command(["git", "pull", "--rebase"], log)
    command([PYTHON, "-m", "pytest", "-q"], log)
    command(["node", "--test", "tests/test_frontend.mjs"], log)
    command(["node", "--test", "tests/test_deploy_pages.cjs"], log)
    database = OUTPUT / "finviz_history.db"
    with sqlite3.connect((ROOT / "web-data/finviz_history.db").as_uri() + "?mode=ro", uri=True) as source:
        with sqlite3.connect(database) as destination:
            source.backup(destination)
    for attempt in range(3):
        try:
            command([PYTHON, "-m", "src.main", "scan", "--db", database, "--format", "json",
                     "--output", OUTPUT / "latest-scan.json"], log)
            break
        except subprocess.CalledProcessError:
            if attempt == 2:
                raise
    sys.path.insert(0, str(ROOT))
    from src.web import make_handler
    browser_check(make_handler(database), "scripts/check_dashboard.py", log)
    static = OUTPUT / "site"
    command([PYTHON, "-m", "src.static_site", "--db", database, "--output", static], log)
    browser_check(partial(SimpleHTTPRequestHandler, directory=str(static)), "scripts/check_static_site.py", log,
                  "--require-current", "--output", OUTPUT / "preview")
    if publish:
        command([PYTHON, "scripts/publish_local_scan.py", OUTPUT / "latest-scan.json"], log, timeout=1800)
    verify_live(log)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true", help="Run checks without starting a repair agent")
    parser.add_argument("--if-needed", action="store_true", help="Recover stale/failed daily data; otherwise verify the live browser only")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "maintenance.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("A daily maintenance run is already active.")
            return
        if args.if_needed and not maintenance_needed():
            now = datetime.now(ZoneInfo("America/Monterrey"))
            if now.hour < 7:
                print("Before the daily collection time; no recovery needed.", flush=True)
                return
            # A valid JSON bundle alone does not prove the app works in a browser.
            with (OUTPUT / "monitor.log").open("w") as log:
                try:
                    verify_live(log)
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                    print("Live browser check failed; starting full maintenance.", flush=True)
                else:
                    (OUTPUT / "monitor.json").write_text(json.dumps({
                        "checked_at": now.isoformat(), "passed": True, "recovery_needed": False,
                    }, indent=2) + "\n")
                    print("Today's published scan and browser checks are healthy.", flush=True)
                    return
        started = datetime.now().astimezone().isoformat()
        log_path = OUTPUT / "latest.log"
        report = {"started_at": started, "passed": False, "repair_attempted": False, "log": str(log_path)}
        with log_path.open("w") as log:
            try:
                try:
                    check(log, publish=not args.check_only)
                except Exception as error:
                    report["initial_error"] = str(error)
                    log.write(f"\nHealth check failed: {error}\n")
                    log.flush()
                    if args.check_only:
                        raise
                    codex = shutil.which("codex")
                    if not codex:
                        raise RuntimeError("Codex CLI is unavailable for the repair attempt") from error
                    report["repair_attempted"] = True
                    prompt = (ROOT / "scripts/daily_maintenance_prompt.txt").read_text()
                    command([codex, "exec", "--approve-for-me", "-C", ROOT,
                             "-o", OUTPUT / "repair-report.txt", prompt], log, timeout=3600)
                    check(log, publish=not args.check_only)
                report["passed"] = True
            except Exception as error:
                report["error"] = str(error)
                print(f"Daily maintenance needs attention: {error}", flush=True)
            finally:
                report["finished_at"] = datetime.now().astimezone().isoformat()
                (OUTPUT / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
                print(json.dumps(report), flush=True)
        if not report["passed"]:
            sys.exit(1)


if __name__ == "__main__":
    main()
