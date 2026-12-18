#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
python_bin="${INSURETWIN_PYTHON:-/opt/anaconda3/envs/insuretwin/bin/python}"
cd "$project_dir/backend" && "$python_bin" -m pip install -r requirements.txt
cd "$project_dir/frontend" && npm ci
echo "Setup complete. Use make backend and make frontend in separate terminals."
