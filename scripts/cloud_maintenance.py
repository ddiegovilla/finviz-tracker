"""Cloud checks/recovery for Dot; Dot handles code repairs in its own task.

This entry point never invokes the locally authenticated Codex CLI.
"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts import daily_maintenance as maintenance


def check_cloud(log, *, publish=False, if_needed=False):
    if if_needed and not maintenance.maintenance_needed():
        maintenance.verify_live(log)
        return "healthy"
    if publish:
        # Publish from an isolated main checkout so the exact history is pushed.
        branch = subprocess.check_output(
            ["git", "branch", "--show-current"], cwd=ROOT, text=True,
        ).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip()
        if branch != "main" or dirty:
            raise RuntimeError("Cloud publication needs a clean dedicated main checkout; preserve task changes first")
    maintenance.check(log, publish=publish)
    return "recovered" if publish else "checked"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Publish a verified scan; requires GitHub write/workflow access")
    parser.add_argument("--if-needed", action="store_true", help="Check the live app and only collect again when unhealthy")
    args = parser.parse_args()
    output = ROOT / "data/cloud-health"
    output.mkdir(parents=True, exist_ok=True)
    maintenance.OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {"started_at": datetime.now(ZoneInfo("America/Monterrey")).isoformat(),
              "passed": False, "publish_requested": args.publish, "repair_agent_started": False}
    with (output / "latest.log").open("w") as log:
        try:
            report["result"] = check_cloud(log, publish=args.publish, if_needed=args.if_needed)
            report["passed"] = True
        except Exception as error:
            report["error"] = str(error)
            log.write(f"\nCloud check failed: {error}\n")
        finally:
            report["finished_at"] = datetime.now(ZoneInfo("America/Monterrey")).isoformat()
            (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
