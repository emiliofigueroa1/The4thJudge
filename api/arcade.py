"""Local read-only projections for the arcade. No scoring parameters are exposed."""

import json
import re
from fastapi import Depends, HTTPException, Query
from fastapi.responses import FileResponse
from .store import Missing


def boards(db, year):
    # history.after is the Java engine's end-of-day rating. Same-day rows agree.
    rows = db.rows(
        """WITH seen AS (
        SELECT h.division,h.fighter_id,h.after AS rating,
            SUM(CASE WHEN p.result='NC' THEN 0 ELSE 1 END)
                OVER (PARTITION BY h.fighter_id,h.division) AS bouts,
            ROW_NUMBER() OVER (PARTITION BY h.fighter_id,h.division
                                ORDER BY f.date DESC,f.fight_id DESC) AS most_recent
        FROM history h JOIN fights f USING(fight_id)
        JOIN participants p USING(fight_id,fighter_id)
        WHERE f.date<=? AND h.division<>'Other'
    ), ranked AS (
        SELECT division,fighter_id,rating,bouts,ROW_NUMBER() OVER
            (PARTITION BY division ORDER BY rating DESC, fighter_id) AS rank
        FROM seen WHERE most_recent=1 AND bouts>=3
    ) SELECT * FROM ranked WHERE rank<=15 ORDER BY division,rank""",
        [f"{year}-12-31"],
    )
    return dict(
        year=year,
        through=min(db.release.get("latest_event", f"{year}-12-31"), f"{year}-12-31"),
        items=rows,
    )


def mount(archive, store, runtime):
    media = runtime / "arcade"

    @archive.get("/roster")
    def roster(db=Depends(store)):
        rows = db.rows(
            """SELECT f.fighter_id AS id,f.name,f.nickname,
             sum(p.result='W') AS w,sum(p.result='L') AS l,sum(p.result='D') AS d,
             sum(p.result='NC') AS nc,max(t.date) AS last,
             group_concat(distinct t.division) AS divisions
             FROM participants p JOIN fighters f USING(fighter_id) JOIN fights t USING(fight_id)
             GROUP BY f.fighter_id ORDER BY w DESC, last DESC, f.name""",
            [],
        )
        source = media / "media.json"
        photos = json.loads(source.read_bytes()) if source.is_file() else {}
        for row in rows:
            key = row["id"]
            data = photos.get(key, {})
            if data.get("code"):
                row.update(code=data["code"], country=data.get("country"))
            if (
                re.fullmatch("[0-9a-f]{16}", key)
                and (media / "portraits" / (key + ".png")).is_file()
            ):
                row["photo"] = "/archive/portrait/" + key
            elif data.get("photo", "").startswith("https://ufc.com/images/styles/"):
                row["photo"] = data["photo"]
        return dict(latest=db.release.get("latest_event"), items=rows)

    @archive.get("/portrait/{key}")
    def portrait(key: str):
        if not re.fullmatch("[0-9a-f]{16}", key):
            raise Missing("photo")
        file = media / "portraits" / (key + ".png")
        if not file.is_file():
            raise Missing("photo")
        return FileResponse(file, media_type="image/png")

    @archive.get("/boards")
    def standings(year: int = Query(..., ge=2012, le=2100), db=Depends(store)):
        if year > int(db.release["latest_event"][:4]):
            raise HTTPException(404, "Year unavailable")
        return boards(db, year)

    @archive.get("/form/{key}")
    def form(key: str, division: str = Query(..., min_length=1, max_length=48), db=Depends(store)):
        # Summaries only. Frontend handles the imaginary round comparison.
        baseline = db.statistics(key, division)
        rounds = db.rows(
            """SELECT s.round_no,COUNT(*) AS samples,AVG(s.score) AS average
             FROM scores s JOIN fights f USING(fight_id)
             WHERE s.fighter_id=? AND f.division=? AND s.round_no BETWEEN 1 AND 5
             GROUP BY s.round_no ORDER BY s.round_no""",
            [key, division],
        )
        return dict(
            id=key, bouts=baseline["bouts"], performance=baseline["performance"], rounds=rounds
        )
