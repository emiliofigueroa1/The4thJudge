# Source from a launcher after changing to the repository root.
# Prefer an explicit interpreter, then the project env, then a prior sibling installation.
export PYTHONDONTWRITEBYTECODE=1 DBT_SEND_ANONYMOUS_USAGE_STATS=false NEXT_TELEMETRY_DISABLED=1
export DO_NOT_TRACK=1
if [[ -x .runtime/bin/javac && -z "${JAVA_HOME:-}" ]]; then export JAVA_HOME="$PWD/.runtime"; fi
if [[ -n "${JAVA_HOME:-}" ]]; then export PATH="$JAVA_HOME/bin:$PATH"; fi
APP_PYTHON="${JUDGE_PYTHON:-$PWD/.venv/bin/python}"
if [[ -z "${JUDGE_PYTHON:-}" && -x ../The4thJudge-Private/.venv/bin/python ]] &&
   ! "$APP_PYTHON" -c 'import fastapi, cryptography' 2>/dev/null; then
   APP_PYTHON="$PWD/../The4thJudge-Private/.venv/bin/python"
fi
FEED_PYTHON="${JUDGE_FEED_PYTHON:-$PWD/.venv/bin/python3}"
DBT_PYTHON="${JUDGE_DBT_PYTHON:-$PWD/.venv-dbt/bin/python}"
if [[ -z "${JUDGE_DBT_PYTHON:-}" && ! -x "$DBT_PYTHON" && -x ../The4thJudge-Private/.venv-dbt/bin/python ]]; then
  DBT_PYTHON="$PWD/../The4thJudge-Private/.venv-dbt/bin/python"
fi
NODE="${JUDGE_NODE:-$(command -v node || true)}"
if [[ -z "${JUDGE_NODE:-}" && -x "$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node" ]]; then
  NODE="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node"
fi
export JUDGE_NODE="$NODE"
