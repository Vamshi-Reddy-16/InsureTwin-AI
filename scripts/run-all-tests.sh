#!/usr/bin/env bash
set -euo pipefail
project_dir="$(cd "$(dirname "$0")/.." && pwd)"
python_bin="${INSURETWIN_PYTHON:-/opt/anaconda3/envs/insuretwin/bin/python}"
(cd "$project_dir/backend" && "$python_bin" -m pytest -q && "$python_bin" -m pip check)
(cd "$project_dir/frontend" && npm run lint && npm test -- --run && npm run build)
(cd "$project_dir/backend" && "$python_bin" -m evaluation.runner)
