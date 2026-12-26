#!/bin/zsh
# Owner-only key for this checkout. It is separate from the private API credentials.
set -eu
umask 077
cd "$(dirname "$0")"
python3 - <<'PY'
from pathlib import Path
import secrets
import re

folder = Path("runtime/apex-state")
folder.mkdir(parents=True, exist_ok=True, mode=0o700)
key = folder / "access.key"
if not key.exists():
    with key.open("x") as stream:
        stream.write(secrets.token_hex(32))
if key.is_symlink() or key.stat().st_mode & 0o077:
    raise SystemExit("Expected an owner-only key file.")
value = key.read_text().strip()
if not re.fullmatch("[a-f0-9]{64}", value):
    raise SystemExit("Invalid key file. See docs/DEVELOPMENT.md for rotation.")
print("Paste this local key into The Apex. Keep it private.\n")
print(value)
PY
