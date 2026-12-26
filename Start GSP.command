#!/bin/zsh
set -eu
unsetopt BG_NICE
cd "$(dirname "$0")"
umask 077
source scripts/environment.zsh
if [[ ! -s runtime/serving.sqlite ]]; then "$APP_PYTHON" -m pipeline.build; fi
echo "Open the dashboard at http://127.0.0.1:8442/  (no code needed)"
echo "The script API uses https://127.0.0.1:8443/  •  Press Control-C to stop both."
"$APP_PYTHON" -m api.server &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true' EXIT
"$APP_PYTHON" -m api.server --dashboard-only
