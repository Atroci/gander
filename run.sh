#!/usr/bin/env bash
# Rental watcher. From the repository root:
#   ./run.sh [--all] [--json] [--dry] [--no-verify] [--sources a,b] [--areas a,b] [--config file]
# Prints listings that are new since the last run. The first run prints every current match.
# Logs append under paths.log_dir (default: logs/). Override with WATCH_LOG_DIR.
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
  PY=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  PY="python"
fi

if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  exec "$PY" watch.py "$@"
fi

CFG="${WATCH_CONFIG:-watch.config.yaml}"
if [ -n "${WATCH_LOG_DIR:-}" ]; then
  LOG_DIR="$WATCH_LOG_DIR"
elif [ -f "$CFG" ]; then
  LOG_DIR="$("$PY" -c 'import sys, yaml
from pathlib import Path
data = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8")) or {}
print(((data.get("paths") or {}).get("log_dir")) or "logs")' "$CFG")"
else
  LOG_DIR="logs"
fi

mkdir -p "$LOG_DIR"
set +e
"$PY" watch.py "$@" 2>&1 | tee -a "$LOG_DIR/run-$(date +%Y%m%d).log"
exit "${PIPESTATUS[0]}"
