#!/bin/zsh
set -eu
unsetopt BG_NICE
cd "$(dirname "$0")"
umask 077
if [[ ! -s runtime/serving.sqlite ]]; then .venv/bin/python -m pipeline.build; fi
echo "Open the dashboard at http://127.0.0.1:8442/  (no code needed)"
echo "The script API uses https://127.0.0.1:8443/  •  Press Control-C to stop both."
.venv/bin/python -m api.server &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true' EXIT
.venv/bin/python -m api.server --dashboard-only
