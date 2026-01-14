#!/usr/bin/env bash
set -euo pipefail

: "${WX_DB_URL:?WX_DB_URL must be set}"
DATA_DIR=${DATA_DIR:-./data/wx_data}

if [[ ! -d "$DATA_DIR" ]]; then
  echo "DATA_DIR does not exist: $DATA_DIR" >&2
  exit 1
fi

count_rows() {
  docker compose exec -T db psql -U "${POSTGRES_USER:-wx}" -d "${POSTGRES_DB:-wx}" -t -A -c "SELECT COUNT(*) FROM weather_observation;" | tr -d '[:space:]'
}

before=$(count_rows || echo "0")

DATA_DIR="$DATA_DIR" docker compose run --rm ingest >/dev/null
mid=$(count_rows)

DATA_DIR="$DATA_DIR" docker compose run --rm ingest >/dev/null
after=$(count_rows)

if [[ "$mid" != "$after" ]]; then
  echo "ingest not idempotent: after first=$mid after second=$after" >&2
  exit 1
fi

echo "ok_ingest_idempotent before=$before after=$after"
