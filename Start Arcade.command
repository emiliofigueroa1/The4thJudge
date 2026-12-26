#!/bin/zsh
set -eu
unsetopt BG_NICE
cd "$(dirname "$0")"
umask 077
source scripts/environment.zsh
url=http://127.0.0.1:8445/
if curl --noproxy '*' -fsS --max-time 2 "$url" 2>/dev/null | grep -q '<title>The Fourth Judge</title>'; then
  open "$url"
  exit 0
fi
if [[ ! -s runtime/serving.sqlite ]]; then "$APP_PYTHON" -m pipeline.build; fi
echo "Opening The Fourth Judge at $url"
echo "Keep this window open while using the arcade. Press Control-C to stop."
(
  for i in {1..50}; do
    if curl --noproxy '*' -fsS --max-time 1 "$url" 2>/dev/null | grep -q '<title>The Fourth Judge</title>'; then
      open "$url"
      exit 0
    fi
    sleep 0.2
  done
) &
exec "$APP_PYTHON" -B -m api.server --dashboard-only --port 8445
