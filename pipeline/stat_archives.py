"""Two self-contained local SQLite archives from the same checked round observations."""

from .contract import METRICS, ensure

# Archive recorded results even when they have no separate scoring factor.
LANDED = ["knockdowns", "reversals", "control_seconds"] + [
    m for m in METRICS if m.endswith("_landed")
]
KEYS = ["fight_id", "side", "round_no", "seconds", "audit_status"]


def add_views(db, schema, fields):
    db.execute(f"CREATE UNIQUE INDEX {schema}.ix_side ON bout_sides(fight_id,side)")
    db.execute(f"CREATE INDEX {schema}.ix_fighter ON bout_sides(fighter_id,date)")
    db.execute(f"CREATE INDEX {schema}.ix_name ON bout_sides(fighter COLLATE NOCASE,date)")
    measurements = ",".join("r." + field for field in fields)
    db.execute(f"""CREATE VIEW {schema}.fighter_rounds AS
        SELECT b.*,r.round_no,r.seconds,r.audit_status,{measurements}
        FROM bout_sides b JOIN rounds r USING(fight_id,side)""")
    # Null out just the incomplete metric. Never report a partial sum as a fight total.
    totals = ",".join(
        f"CASE WHEN count(r.{m})=b.end_round AND count(r.round_no)=b.end_round "
        f"THEN sum(r.{m}) END AS {m}"
        for m in ["seconds", *fields]
    )
    db.execute(f"""CREATE VIEW {schema}.fight_totals AS
        SELECT b.*,count(r.round_no) AS rounds_recorded,{totals}
        FROM bout_sides b LEFT JOIN rounds r USING(fight_id,side)
        GROUP BY b.fight_id,b.side""")


def materialize(db, directory):
    # s2 is the new, private rounds.sqlite in the build's temporary directory.
    # Include unlinked fighters by pairing on fight and side, even without IDs.
    db.execute("""CREATE TABLE s2.bout_sides AS
        SELECT f.fight_id,p.side,f.date,f.event_id,f.event,f.division,f.method,f.end_round,
               f.end_time,f.decision,p.fighter_id,n.fighter,q.fighter_id AS opponent_id,
               other.fighter AS opponent,p.result,(e.fight_id IS NOT NULL) AS eligible
        FROM stg_fights f JOIN stg_participants p USING(fight_id)
        JOIN stg_participants q ON q.fight_id=p.fight_id AND q.side=3-p.side
        JOIN s2.source_names n ON n.fight_id=p.fight_id AND n.side=p.side
        JOIN s2.source_names other ON other.fight_id=q.fight_id AND other.side=q.side
        LEFT JOIN eligible_fights e ON e.fight_id=f.fight_id
        ORDER BY f.fight_id,p.side""")
    db.execute("DROP TABLE s2.source_names")
    add_views(db, "s2", METRICS)

    db.execute("ATTACH DATABASE ? AS landed", ((directory / "landed.sqlite").as_uri(),))
    db.execute("CREATE TABLE landed.bout_sides AS SELECT * FROM s2.bout_sides")
    fields = ",".join([*KEYS, *LANDED])
    db.execute(f"CREATE TABLE landed.rounds AS SELECT {fields} FROM s2.rounds")
    db.execute("CREATE UNIQUE INDEX landed.ix_round ON rounds(fight_id,side,round_no)")
    add_views(db, "landed", LANDED)

    fights = db.execute("SELECT count(*) FROM stg_fights").fetchone()[0]
    rounds, measured = db.execute(
        "SELECT count(*),count(DISTINCT fight_id) FROM s2.rounds"
    ).fetchone()
    for schema in ("s2", "landed"):
        ensure(
            db.execute(f"SELECT count(*) FROM {schema}.fight_totals").fetchone()[0] == fights * 2,
            "Incomplete fight coverage in " + schema,
        )
        ensure(
            db.execute(f"SELECT count(*) FROM {schema}.fighter_rounds").fetchone()[0] == rounds,
            "Incomplete round coverage in " + schema,
        )
        ensure(
            db.execute(f"PRAGMA {schema}.quick_check").fetchone()[0] == "ok",
            "Failed statistics integrity check in " + schema,
        )
    # Check the exact same landed values, including NULLs, go to Java for every eligible row.
    projection = ",".join(["fight_id", "side", "round_no", "seconds", *LANDED])
    java = f"SELECT {projection} FROM fct_java_input"
    verified = f"SELECT {projection} FROM landed.fighter_rounds WHERE eligible=1"
    for left, right in ((java, verified), (verified, java)):
        ensure(
            not db.execute(left + " EXCEPT " + right + " LIMIT 1").fetchone(),
            "Landed archive and Java projection disagree",
        )
    return dict(
        fights=fights,
        fights_with_rounds=measured,
        fighter_rounds=rounds,
        full_metrics=len(METRICS),
        landed_metrics=len(LANDED),
    )
