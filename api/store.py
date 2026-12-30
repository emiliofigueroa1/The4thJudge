"""Explicit output projections over one immutable published release per request."""

from contextlib import closing, contextmanager
import sqlite3
import json
import re


class Missing(LookupError):
    pass


@contextmanager
def snapshot(path):
    # Publisher replaces the entire file. Do not point this at a live WAL database.
    with closing(
        sqlite3.connect(
            path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True, check_same_thread=False
        )
    ) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        yield Store(db)


def one(rows, name):
    if not rows:
        raise Missing(name)
    return rows[0]


# Column lists are static. No identifier or SQL fragment comes from a client.
FIGHT = """SELECT f.fight_id,f.event_id,f.event,f.date,f.division,f.method,
                  f.end_round,f.end_time,f.referee,a.fighter_id first_id,fa.name first_name,
                  a.result first_result,b.fighter_id second_id,fb.name second_name,b.result second_result
           FROM fights f
           JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
           JOIN participants b ON b.fight_id=f.fight_id AND b.side=2
           JOIN fighters fa ON fa.fighter_id=a.fighter_id
           JOIN fighters fb ON fb.fighter_id=b.fighter_id"""
ROUND_FIELDS = """r.side,p.fighter_id,r.round_no,r.seconds,r.knockdowns,r.submission_attempts,
 r.reversals,r.control_seconds,r.significant_landed,r.significant_attempted,
 r.total_landed,r.total_attempted,r.takedowns_landed,r.takedowns_attempted,
 r.head_landed,r.head_attempted,r.body_landed,r.body_attempted,r.leg_landed,r.leg_attempted,
 r.distance_landed,r.distance_attempted,r.clinch_landed,r.clinch_attempted,
 r.ground_landed,r.ground_attempted"""


class Store:
    def __init__(self, db):
        self.db = db
        self.release = dict(
            db.execute("SELECT key,value FROM metadata WHERE key IN ('release_id','latest_event')")
        )

    def rows(self, sql, args=()):
        return [dict(row) for row in self.db.execute(sql, args)]

    def page(self, sql, args, order, offset, limit):
        total = self.db.execute("SELECT count(*) FROM (" + sql + ")", args).fetchone()[0]
        items = self.rows(sql + " ORDER BY " + order + " LIMIT ? OFFSET ?", (*args, limit, offset))
        return dict(
            total=total,
            offset=offset,
            next_offset=offset + limit if offset + limit < total else None,
            items=items,
        )

    def fighters(self, search, offset, limit):
        return self.page(
            """SELECT fighter_id,name,nickname FROM fighters
          WHERE instr(lower(name),lower(?)) OR instr(lower(coalesce(nickname,'')),lower(?))""",
            [search, search],
            "name COLLATE NOCASE,fighter_id",
            offset,
            limit,
        )

    def fighter(self, key):
        return one(
            self.rows(
                """SELECT fighter_id,name,nickname,dob,height,reach,stance
                                FROM fighters WHERE fighter_id=?""",
                [key],
            ),
            "fighter",
        )

    def history(self, key, offset, limit):
        self.fighter(key)
        return self.page(
            FIGHT + " WHERE a.fighter_id=? OR b.fighter_id=?",
            [key, key],
            "f.date DESC,f.fight_id",
            offset,
            limit,
        )

    def statistics(self, key, division):
        return one(
            self.rows(
                """SELECT fighter_id,division,bouts,seconds,performance,
                 significant_landed_per_minute,significant_accuracy,takedowns_per_15,
                 knockdowns_per_15,control_per_15 FROM careers
                 WHERE fighter_id=? AND division=? COLLATE NOCASE""",
                [key, division],
            ),
            "career",
        )

    def decisions(self, search, event_id, fighter_id, division, offset, limit):
        sql, args = FIGHT + " WHERE f.decision=1", []
        search = search.strip()
        if search:
            pair = re.split(r"\s+vs\.?\s+", search, maxsplit=1, flags=re.I)
            # A colon marks an event title, including cards that put the matchup first.
            if len(pair) == 2 and ":" not in search and not search.upper().startswith("UFC "):
                sql += """ AND ((instr(lower(fa.name),lower(?)) AND instr(lower(fb.name),lower(?)))
                          OR (instr(lower(fa.name),lower(?)) AND instr(lower(fb.name),lower(?))))"""
                args.extend([*pair, *reversed(pair)])
            else:
                sql += """ AND (instr(lower(fa.name),lower(?)) OR instr(lower(fb.name),lower(?))
                            OR instr(lower(f.event),lower(?)) OR f.fight_id=?)"""
                args.extend([search] * 4)
        if event_id:
            sql += " AND f.event_id=?"
            args.append(event_id)
        if fighter_id:
            sql += " AND (a.fighter_id=? OR b.fighter_id=?)"
            args.extend([fighter_id] * 2)
        if division:
            sql += " AND f.division=? COLLATE NOCASE"
            args.append(division)
        results = self.page(sql, args, "f.date DESC,f.fight_id", offset, limit)
        for item in results["items"]:
            self.meeting(item)
        return results

    def meeting(self, item):
        # Both IDs, independent of corner order. Include prior stoppages.
        bouts = self.rows(
            """SELECT f.fight_id FROM participants a
            JOIN participants b USING(fight_id) JOIN fights f USING(fight_id)
            WHERE a.fighter_id=? AND b.fighter_id=? ORDER BY f.date,f.fight_id""",
            [item["first_id"], item["second_id"]],
        )
        ids = [r["fight_id"] for r in bouts]
        item.update(meeting=ids.index(item["fight_id"]) + 1, meetings=len(ids))
        return item

    def decision(self, fid):
        return self.meeting(
            one(self.rows(FIGHT + " WHERE f.decision=1 AND f.fight_id=?", [fid]), "decision")
        )

    def evidence(self, fid, mode, number=None):
        f = self.decision(fid)
        result = dict(fight_id=fid, fighter_order=[f["first_id"], f["second_id"]])
        if mode == "rounds":
            items = self.rows(
                "SELECT "
                + ROUND_FIELDS
                + """ FROM rounds r
                 JOIN participants p USING(fight_id,side)
                 WHERE r.fight_id=? AND (? IS NULL OR r.round_no=?) ORDER BY r.round_no,r.side""",
                [fid, number, number],
            )
            if number and number > f["end_round"]:
                raise Missing("round")
        elif mode == "judges":
            items = self.rows(
                """SELECT judge,sum(first) first_total,sum(second) second_total
                       FROM judge_rounds WHERE fight_id=? GROUP BY judge ORDER BY judge""",
                [fid],
            )
            if self.db.execute("SELECT 1 FROM sqlite_master WHERE name='card_checks'").fetchone():
                report = one(
                    self.rows("SELECT report FROM card_checks WHERE fight_id=?", [fid]), "evidence"
                )
                evidence = json.loads(report["report"])
                fallback = evidence.pop("totals")
                if not items:
                    items = fallback
                result["evidence"] = evidence
            result["rounds"] = self.rows(
                """SELECT judge,round_no,first,second FROM judge_rounds
                WHERE fight_id=? ORDER BY judge,round_no""",
                [fid],
            )
        elif mode == "scorecards":
            items = self.rows(
                """SELECT judge,round_no,first,second,source FROM judge_rounds
                     WHERE fight_id=? ORDER BY judge,round_no""",
                [fid],
            )
        elif mode == "statistical-scorecard":
            items = self.rows(
                """SELECT round_no,side,fighter_id,score
                     FROM scores WHERE fight_id=? AND round_no>0 ORDER BY round_no,side""",
                [fid],
            )
            summary = self.rows(
                """SELECT rounds_a,rounds_b,ties,winner_side
                     FROM verdicts WHERE fight_id=?""",
                [fid],
            )
            if len(items) != 2 * f["end_round"] or not summary:
                items = []
            result.update(score_maximum=100, verdict=summary[0] if items else None)
        else:
            raise ValueError("Unknown resource")
        return dict(result, status="available" if items else "unavailable", items=items)

    def rankings(self, division, provisional, offset, limit):
        return self.page(
            """SELECT r.fighter_id,f.name,r.division,r.rank,r.rating,r.bouts,r.provisional
             FROM ratings r JOIN fighters f USING(fighter_id)
             WHERE r.division=? COLLATE NOCASE AND (? OR (r.provisional=0 AND r.rank IS NOT NULL))""",
            [division, provisional],
            "r.rank IS NULL,r.rank,r.fighter_id",
            offset,
            limit,
        )

    def elo(self, key, division, offset, limit):
        rating = one(
            self.rows(
                """SELECT fighter_id,division,rank,rating,bouts,provisional
                  FROM ratings WHERE fighter_id=? AND division=? COLLATE NOCASE""",
                [key, division],
            ),
            "rating",
        )
        changes = self.page(
            """SELECT h.fight_id,f.date,h.before,h.after
             FROM history h JOIN fights f USING(fight_id)
             WHERE h.fighter_id=? AND h.division=? COLLATE NOCASE""",
            [key, division],
            "f.date DESC,h.fight_id",
            offset,
            limit,
        )
        return dict(changes, current=rating)

    def distributions(self, division):
        items = self.rows(
            """SELECT division,metric,n,mean,p25,median,p75
                  FROM division_stats WHERE division=? COLLATE NOCASE ORDER BY metric""",
            [division],
        )
        one(items, "division")
        return dict(round_seconds=300, items=items)
