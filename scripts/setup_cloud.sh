#!/usr/bin/env bash
# Install the Linux environment used by Dot's cloud coding tasks.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12 or newer is required"'
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-browser.txt
.venv/bin/python -m playwright install --with-deps chromium
echo "Cloud dependencies installed. Live Finviz access and publishing still need verification."
