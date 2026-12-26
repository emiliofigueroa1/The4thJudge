#!/bin/zsh
set -eu
unsetopt BG_NICE
umask 077
cd "$(dirname "$0")/frontend"
export NEXT_TELEMETRY_DISABLED=1
ready() {
  /usr/bin/curl --noproxy '*' -fsS --max-time 2 "$url" 2>/dev/null | /usr/bin/grep -q 'href="/apex"'
}
# Prefer a running replay preview if the previous build still occupies port 3000.
for port in 3006 3005 3004 3003 3002 3001 3000; do
  url="http://127.0.0.1:$port/"
  if ready; then
    /usr/bin/open "$url"
    exit 0
  fi
done
NODE="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
if [[ ! -x "$NODE" ]]; then
  export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
  NODE="$(command -v node || true)"
fi
if [[ ! -x "$NODE" || ! -f node_modules/next/dist/bin/next || ! -s ../runtime/serving.sqlite ]]; then
  echo "Missing Node, Next.js or the local snapshot. See frontend/README.md."
  exit 1
fi
if [[ ! -s .next/BUILD_ID ]] || [[ -n "$(find app components lib public next.config.mjs package*.json -newer .next/BUILD_ID -print -quit)" ]]; then
  "$NODE" node_modules/next/dist/bin/next build --webpack
fi
echo "Opening The Fourth Judge at $url"
echo "Keep this window open while using the arcade. Press Control-C to stop."
(
  for i in {1..60}; do
    if ready; then
      /usr/bin/open "$url"
      exit 0
    fi
    sleep 0.25
  done
) &
exec "$NODE" node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3000
