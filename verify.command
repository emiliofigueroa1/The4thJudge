#!/bin/zsh
# No scrape, upload, production rebuild or review write. The site test builds an isolated copy.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
source scripts/environment.zsh
if [[ "${1:-}" != "" && "${1:-}" != "--fixtures" ]]; then
  echo "Usage: ./verify.command [--fixtures]" >&2
  exit 2
fi
for bin in "$APP_PYTHON" "$FEED_PYTHON" "$NODE"; do
  [[ -x "$bin" ]] || { echo "Missing interpreter $bin. See docs/DEVELOPMENT.md." >&2; exit 1; }
done
"$FEED_PYTHON" -c 'import bs4'
echo "Offline tests with synthetic data"
"$APP_PYTHON" -m unittest -v api.test_api tests.test_checkout tests.test_credit_index tests.test_contracts tests.test_official_agent tests.test_engine warehouse.check.test_projection
"$FEED_PYTHON" -m unittest -v tests.test_mma_agent tests.test_direct_rounds
(cd frontend; "$NODE" --test tests/credits.test.mjs tests/consent.test.mjs tests/top-fights.test.mjs tests/developer.test.mjs tests/display.test.mjs)
if [[ "${1:-}" == "--fixtures" ]]; then exit 0; fi
[[ -s runtime/serving.sqlite ]] || { echo "No local release. See docs/DEVELOPMENT.md." >&2; exit 1; }
echo "Historical archive, lab and rebuild checks"
"$APP_PYTHON" -m unittest -v tests.test_arcade tests.test_consensus tests.test_release tests.test_apex tests.test_interactions tests.test_snapshot tests.test_safety
(cd legacy; "$FEED_PYTHON" -m unittest -v test_ingestion test_modern test_round_agent test_scorecard_agent test_ratings)
(cd frontend; "$NODE" --test tests/directory.test.mjs tests/visitor.test.mjs tests/apex.test.mjs tests/archive.test.mjs tests/insights.test.mjs)
"$DBT_PYTHON" warehouse/check/parse_offline.py
"$APP_PYTHON" -m pipeline.s3
"$APP_PYTHON" -m pipeline.evaluate
"$APP_PYTHON" -m tests.live
"$APP_PYTHON" -m unittest -v tests.test_site
echo "All local checks passed."
