"""Create or verify an authenticated encrypted recovery archive. Never copy runtime secrets."""

from pathlib import Path
import argparse, io, os, zipfile
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .contract import ROOT, ensure
from .s3 import current

MAGIC = b"T4J-AES256-GCM-01"
DEFAULT_KEY = ROOT.parent / ".fourthjudge-keys" / "gsp.key"


def members():
    for folder in ["api", "frontend/classic", "pipeline", "warehouse", "engine", "tests", "docs"]:
        for f in sorted((ROOT / folder).rglob("*")):
            parts = f.relative_to(ROOT).parts
            if any(
                d in {"__pycache__", "target", "logs", "dbt_packages", ".checks", ".venv"}
                for d in parts
            ):
                continue
            if (
                f.name == "profiles.yml"
                or f.name.startswith(".")
                or not f.is_file()
                or f.is_symlink()
            ):
                continue
            if f.suffix not in (
                ".py",
                ".java",
                ".sql",
                ".md",
                ".txt",
                ".yml",
                ".example",
                ".js",
                ".html",
                ".css",
                ".ps1",
                ".docx",
                ".xlsx",
                ".json",
                ".png",
                ".ttf",
            ):
                continue
            yield f, str(f.relative_to(ROOT))
    for name in [
        ".gitignore",
        "README.md",
        "GSP.md",
        "requirements.txt",
        "Start GSP.command",
        "Start Arcade.command",
        "verify.command",
    ]:
        if (ROOT / name).is_file():
            yield ROOT / name, name
    build = current()
    for f in [
        build / "report.json",
        build / "input.tsv",
        *(build / "private").glob("*.tsv"),
        *(build / "data").glob("*.sqlite"),
        build / "serving.sqlite",
    ]:
        yield f, "release/" + str(f.relative_to(build))


def seal(dest, key):
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED) as z:
        for f, name in members():
            z.write(f, name)
    nonce = os.urandom(12)
    cipher = AESGCM(key).encrypt(nonce, payload.getvalue(), MAGIC)
    with dest.open("xb") as out:
        out.write(MAGIC + nonce + cipher)


def read(dest, key):
    data = dest.read_bytes()
    ensure(data.startswith(MAGIC), "Invalid archive")
    data = data[len(MAGIC) :]
    plain = AESGCM(key).decrypt(data[:12], data[12:], MAGIC)
    with zipfile.ZipFile(io.BytesIO(plain)) as z:
        ensure(z.testzip() is None, "Archive check failed")
        ensure("release/serving.sqlite" in z.namelist(), "Missing release")
    return plain


if __name__ == "__main__":
    os.umask(0o077)
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["create", "verify", "recover"])
    ap.add_argument("file", type=Path)
    ap.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    ap.add_argument("--destination", type=Path, help="New local zip file for recovery only")
    a = ap.parse_args()
    if a.action == "create":
        a.key_file.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
        if not a.key_file.exists():
            with a.key_file.open("xb") as k:
                k.write(AESGCM.generate_key(bit_length=256))
        seal(a.file, a.key_file.read_bytes())
    verified = read(a.file, a.key_file.read_bytes())
    if a.action == "recover":
        ensure(a.destination is not None, "Set --destination to a new private zip path")
        with a.destination.open("xb") as out:
            out.write(verified)
    print("Archive authenticated and checked. Key location:", a.key_file)
