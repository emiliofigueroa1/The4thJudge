"""Publish country fields and source pages only. Never redistribute fight portraits."""

from pathlib import Path
import json
import re

IDENTIFIER = re.compile(r"[a-f0-9]{16}")
PAGE = re.compile(r"https://www\.ufc\.com/(?:event|athlete)/[a-z0-9]+(?:-[a-z0-9]+)*/?")


def valid_page(value):
    return isinstance(value, str) and len(value) <= 200 and bool(PAGE.fullmatch(value))


def check_index(path):
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError("Expected a source index")
    for fid, row in data.items():
        if not IDENTIFIER.fullmatch(fid) or not isinstance(row, dict):
            raise ValueError("Invalid source entry")
        if row.keys() - {"source", "country", "code"}:
            raise ValueError("Unexpected media fields")
        if "source" in row and not valid_page(row["source"]):
            raise ValueError("Invalid UFC page")
        if "code" in row and not re.fullmatch("[A-Z]{2,3}", row["code"]):
            raise ValueError("Invalid country code")
        if "country" in row and not valid_country(row["country"]):
            raise ValueError("Invalid country name")


def valid_country(value):
    return (
        isinstance(value, str)
        and 0 < len(value) <= 80
        and all(c.isalpha() or c in " .,'’()-" for c in value)
    )


def export_credits(arcade: Path, destination: Path):
    if arcade.is_symlink() or (arcade / "media.json").is_symlink():
        raise ValueError("Unexpected linked source")
    index = {}
    for fid, row in json.loads((arcade / "media.json").read_text()).items():
        if not IDENTIFIER.fullmatch(fid) or not isinstance(row, dict):
            continue
        item = {}
        if valid_country(row.get("country")):
            item["country"] = row["country"]
        if re.fullmatch("[A-Z]{2,3}", str(row.get("code", ""))):
            item["code"] = row["code"]
        slug = row.get("photo_card")
        if isinstance(slug, str) and slug.startswith("ufc-"):
            url = "https://www.ufc.com/event/" + slug
            if valid_page(url):
                item["source"] = url
        if item:
            index[fid] = item
    refs = arcade / "portraits"
    if refs.is_symlink():
        raise ValueError("Unexpected linked directory")
    for file in sorted(refs.glob("*.json")):
        if not IDENTIFIER.fullmatch(file.stem) or file.is_symlink() or not file.is_file():
            continue
        try:
            row = json.loads(file.read_text())
        except (OSError, ValueError):
            continue
        if (
            isinstance(row, dict)
            and row.get("fighter_id") == file.stem
            and valid_page(row.get("source"))
        ):
            index.setdefault(file.stem, {})["source"] = row["source"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(index, sort_keys=True, ensure_ascii=False))
    check_index(destination)
