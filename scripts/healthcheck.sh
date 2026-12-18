#!/usr/bin/env bash
set -euo pipefail
curl --fail --silent --show-error "${INSURETWIN_API_URL:-http://localhost:8000}/api/health/ready"
