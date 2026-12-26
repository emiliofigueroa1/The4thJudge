"""Offline index of downloaded official event cards. Run with the collector environment."""

import json, re, sqlite3, unicodedata
from pathlib import Path
from contextlib import closing
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1] / "runtime"
CACHE = ROOT / "arcade"


def key(name):
    return re.sub(
        "[^a-z0-9]",
        "",
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower(),
    )


def index():
    with closing(sqlite3.connect((ROOT / "serving.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        pairs = {}
        for (
            fid,
            name,
            opponent,
        ) in db.execute("""SELECT a.fighter_id,x.name,y.name FROM participants a
             JOIN participants b ON a.fight_id=b.fight_id AND a.side<>b.side
             JOIN fighters x ON a.fighter_id=x.fighter_id JOIN fighters y ON b.fighter_id=y.fighter_id"""):
            pairs.setdefault((key(name), key(opponent)), set()).add(fid)
    lookup = {}
    cards = sorted(
        CACHE.glob("ufc-*.html"), key=lambda p: int(p.stem[4:]) if p.stem[4:].isdigit() else 303
    )
    for card in cards:
        page = BeautifulSoup(card.read_bytes(), "html.parser")
        for fight in page.select(".c-listing-fight"):
            corners = ["red", "blue"]
            names = [fight.select_one(".c-listing-fight__corner-name--" + side) for side in corners]
            if not all(names):
                continue
            names = [key(n.get_text()) for n in names]
            for i, side in enumerate(corners):
                ids = pairs.get((names[i], names[1 - i]), set())
                if len(ids) != 1:
                    continue
                fid = next(iter(ids))
                image = fight.select_one(".c-listing-fight__corner-image--" + side + " img")
                flag = fight.select_one(".c-listing-fight__country--" + side + " img")
                entry = lookup.setdefault(fid, {})
                src = image.get("src", "") if image else ""
                if (
                    re.fullmatch(
                        r"https://ufc.com/images/styles/event_fight_card_upper_body_of_standing_athlete/s3/[a-zA-Z0-9_.%/+-]+\.png\?itok=[a-zA-Z0-9_-]+",
                        src,
                        re.I,
                    )
                    and "silhouette" not in src.lower()
                ):
                    if not image.get("alt", "").strip() or key(image["alt"]) == names[i]:
                        entry.update(photo=src, photo_card=card.stem)
                code = re.search("/flags/([a-zA-Z]{2})[.]", flag.get("src", "")) if flag else None
                if code:
                    entry.update(
                        code=code[1].upper(),
                        country=flag.get("alt", "").replace(" Flag", ""),
                        flag_card=card.stem,
                    )
    temp = CACHE / "media.tmp"
    temp.write_text(json.dumps(lookup, indent=2))
    temp.replace(CACHE / "media.json")
    print(
        len(cards),
        "event cards,",
        sum("photo" in f for f in lookup.values()),
        "photos,",
        sum("code" in f for f in lookup.values()),
        "flags",
    )


if __name__ == "__main__":
    index()
