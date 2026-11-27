#!/usr/bin/env bash
set -euo pipefail

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export HOME="/root"

ROOT_DIR="/root/kaivylabs"
LOCK_FILE="/tmp/kaivylabs_stats_sync.lock"

exec 9>"${LOCK_FILE}"
if ! flock -n 9; then
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] Another stats sync is running; skipping."
  exit 0
fi

cd "${ROOT_DIR}"

echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] Updating kaivyy telemetry..."
/usr/bin/python3 "${ROOT_DIR}/scripts/update_stats.py"

TARGETS=("data/traffic_history.json" "photos/stats-light.svg" "photos/stats-dark.svg")
if [[ -z "$(/usr/bin/git status --porcelain -- "${TARGETS[@]}")" ]]; then
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] No stats changes; skipping commit."
  exit 0
fi

/usr/bin/git add -- "${TARGETS[@]}"
TODAY_UTC="$(date -u '+%Y-%m-%d')"
/usr/bin/git commit -m "chore(stats): update telemetry snapshot (${TODAY_UTC})"

/usr/bin/git push profile main
if ! /usr/bin/git push origin main; then
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] [warn] Failed to push to origin (kaivylabs); profile push succeeded." >&2
fi

echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] Telemetry sync complete."
