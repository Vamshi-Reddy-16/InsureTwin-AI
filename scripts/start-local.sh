#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
python_bin="${INSURETWIN_PYTHON:-/opt/anaconda3/envs/insuretwin/bin/python}"
(cd "$project_dir/backend" && exec "$python_bin" -m uvicorn app.main:app --reload --port 8000) &
backend_pid=$!
(cd "$project_dir/frontend" && exec npm run dev) &
frontend_pid=$!
trap 'kill "$backend_pid" "$frontend_pid" 2>/dev/null || true' INT TERM EXIT
wait
