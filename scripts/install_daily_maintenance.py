"""Install the requested daily maintenance LaunchAgent for the current Mac user."""

import os
from pathlib import Path
import plistlib
import subprocess


ROOT = Path(__file__).resolve().parent.parent
LABEL = "local.finviz.daily-maintenance"


def main():
    output = ROOT / "data/daily-health"
    output.mkdir(parents=True, exist_ok=True)
    target = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
    target.parent.mkdir(parents=True, exist_ok=True)
    config = {
        "Label": LABEL,
        "ProgramArguments": [str(ROOT / ".venv/bin/python"), str(ROOT / "scripts/daily_maintenance.py")],
        "WorkingDirectory": str(ROOT),
        "StartCalendarInterval": {"Hour": 17, "Minute": 15},
        "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"},
        "StandardOutPath": str(output / "scheduler.log"),
        "StandardErrorPath": str(output / "scheduler-error.log"),
        "ProcessType": "Background",
    }
    target.write_bytes(plistlib.dumps(config))
    service = f"gui/{os.getuid()}/{LABEL}"
    subprocess.run(["launchctl", "bootout", service], capture_output=True)
    subprocess.run(["launchctl", "bootstrap", f"gui/{os.getuid()}", str(target)], check=True)
    subprocess.run(["launchctl", "print", service], check=True)
    print(f"Installed daily maintenance at 17:15 local time: {target}")


if __name__ == "__main__":
    main()
