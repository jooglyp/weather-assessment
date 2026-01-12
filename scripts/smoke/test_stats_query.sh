#!/usr/bin/env bash
set -euo pipefail

API_URL=${API_URL:-http://localhost:8000}

code=$(curl -s -o /dev/null -w "%{http_code}" "$API_URL/api/weather/stats?limit=1&offset=0")
if [[ "$code" != "200" ]]; then
  echo "expected 200 from /api/weather/stats, got $code" >&2
  exit 1
fi

echo "ok_stats_query"
