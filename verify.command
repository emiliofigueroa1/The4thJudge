#!/bin/zsh
set -eu
cd "$(dirname "$0")"
umask 077
export PYTHONDONTWRITEBYTECODE=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false
.venv/bin/python -m unittest api.test_api tests.test_arcade tests.test_release tests.test_official_agent tests.test_consensus tests.test_safety -v
feed_python=${JUDGE_FEED_PYTHON:-"$HOME/Desktop/4thJudge/.venv/bin/python3"}
"$feed_python" -B -m unittest tests.test_mma_agent tests.test_direct_rounds -v
.venv/bin/python warehouse/check/test_projection.py -v
.venv-dbt/bin/python warehouse/check/parse_offline.py
.venv/bin/python -m pipeline.s3
.venv/bin/python -m pipeline.evaluate
.venv/bin/python -m tests.live
