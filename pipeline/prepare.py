"""Read the original project in one read-only transaction and stage the private sources."""

import gzip, hashlib, json, sqlite3
from contextlib import closing
from .contract import BUCKETS, TABLES, METRICS, canonical, seconds, ensure, columns
from .sources.consensus import reconcile

FILES = {
    "base": "all_fights.sqlite",
    "ed": "ufc.sqlite",
    "cards": "scorecards.sqlite",
    "audit": "round_stats.sqlite",
}
LOGICAL = {
    "all-fights": "fights.sqlite",
    "decisions": "decisions.sqlite",
    "round-evidence": "rounds.sqlite",
}


def put(db, name, rows):
    db.execute(f"CREATE TABLE {name} ({TABLES[name]})")
    marks = ",".join("?" for _ in columns(db, name))
    db.executemany(f"INSERT INTO {name} VALUES ({marks})", rows)


def prepare(source, path, timing):
    path.mkdir(parents=True)
    with closing(sqlite3.connect(":memory:", uri=True)) as src:
        for label, file in FILES.items():
            src.execute(
                f"ATTACH DATABASE ? AS {label}", ((source / file).resolve().as_uri() + "?mode=ro",)
            )
        src.create_function("division_label", 1, canonical)
        src.create_function("elapsed", 4, seconds)
        src.execute("PRAGMA query_only=ON")
        src.execute("BEGIN")
        with timing("Fight records"), closing(sqlite3.connect(path / "fights.sqlite")) as out, out:
            put(
                out,
                "fighters",
                src.execute(
                    "SELECT fighter_id,name,nickname,dob,height,reach,stance FROM base.profiles"
                ),
            )
            put(
                out,
                "fights",
                src.execute("""SELECT f.fight_id,e.event_id,e.name,e.date,division_label(f.division),
                f.method,f.end_round,f.end_time,f.referee,f.method IN
                ('Decision - Unanimous','Decision - Split','Decision - Majority')
                FROM base.fights f JOIN base.events e USING(event_id)"""),
            )
            put(
                out,
                "participants",
                src.execute(
                    "SELECT fight_id,side,nullif(trim(fighter_id),''),result FROM base.participants"
                ),
            )
            ensure(
                not out.execute("""SELECT f.fight_id FROM fights f LEFT JOIN participants p USING(fight_id)
                  GROUP BY 1 HAVING count(p.side)<>2 or min(side)<>1 or max(side)<>2""").fetchone(),
                "Invalid fighter pair",
            )
            decisions = set(
                row[0] for row in out.execute("SELECT fight_id FROM fights WHERE decision=1")
            )
            ensure(
                decisions == {row[0] for row in src.execute("SELECT fight_id FROM ed.fights")},
                "Decision projection is stale",
            )
        with (
            timing("Decision evidence"),
            closing(sqlite3.connect(path / "decisions.sqlite")) as out,
            out,
        ):
            ensure(
                not src.execute("""SELECT 1 FROM ed.participants e LEFT JOIN base.participants p USING(fight_id,side)
                JOIN ed.fights d ON d.fight_id=e.fight_id JOIN base.fights b ON b.fight_id=e.fight_id
                WHERE e.fighter_id IS NOT p.fighter_id OR e.result IS NOT p.result OR d.event_id<>b.event_id
                    OR d.end_round<>b.end_round OR d.method<>b.method LIMIT 1""").fetchone(),
                "Inconsistent decision identity",
            )
            rows, reports = reconcile(src, source)
            put(out, "judge_rounds", rows)
            out.execute("CREATE TABLE card_checks(fight_id TEXT PRIMARY KEY, report TEXT NOT NULL)")
            out.executemany("INSERT INTO card_checks VALUES(?,?)", reports)
            available = {r[0] for r in rows}
            put(
                out,
                "decisions",
                (
                    (*r, int(r[0] in available))
                    for r in src.execute("""SELECT f.fight_id,f.method,
                 coalesce(max(case when p.result='W' then p.side end),0)
                 FROM ed.fights f JOIN ed.participants p USING(fight_id) GROUP BY f.fight_id""")
                ),
            )
        with timing("Round evidence"), closing(sqlite3.connect(path / "rounds.sqlite")) as out, out:
            stats = ",".join("r." + m for m in METRICS)
            check = " AND ".join(f"a.{m} IS ref.{m}" for m in METRICS)
            # An intentional, logged decision edit overrides its source copy. The audit verifies the source.
            query = f"""WITH actual AS (SELECT * FROM ed.rounds UNION ALL SELECT r.* FROM base.rounds r
                    WHERE NOT EXISTS(SELECT 1 FROM ed.fights x WHERE x.fight_id=r.fight_id))
                SELECT r.fight_id,r.side,r.round_no,elapsed(f.time_format,f.end_round,f.end_time,r.round_no),
                  CASE WHEN e.date<'2010-01-01' THEN 'legacy' WHEN a.status IS NULL THEN 'unaudited'
                       WHEN a.status='matched' AND {check} THEN 'matched' ELSE 'flagged' END,
                  {stats}
                FROM actual r JOIN base.fights f USING(fight_id) JOIN base.events e USING(event_id)
                JOIN base.rounds ref USING(fight_id,side,round_no)
                LEFT JOIN audit.round_audit a USING(fight_id,side,round_no)"""
            put(out, "rounds", src.execute(query))
            for metric in METRICS:
                if metric.endswith("_landed"):
                    att = metric[:-6] + "attempted"
                    ensure(
                        not out.execute(
                            f"SELECT 1 FROM rounds WHERE {metric}>{att} LIMIT 1"
                        ).fetchone(),
                        "Landed > attempted",
                    )
            for t in ["landed", "attempted"]:
                ensure(
                    not out.execute(f"""SELECT 1 FROM rounds WHERE audit_status='matched' AND
                    (head_{t}+body_{t}+leg_{t}<>significant_{t} OR distance_{t}+clinch_{t}+ground_{t}<>significant_{t}) LIMIT 1""").fetchone(),
                    "Strike totals inconsistent after edits",
                )
            out.execute(
                "CREATE TABLE edits(edited_utc TEXT,fight_id TEXT,side INTEGER,round_no INTEGER,metric TEXT,previous INTEGER,current INTEGER)"
            )
            out.executemany(
                "INSERT INTO edits VALUES (?,?,?,?,?,?,?)", src.execute("SELECT * FROM ed.edits")
            )
            out.execute(
                "CREATE TABLE source_names(fight_id TEXT,side INTEGER,fighter TEXT,PRIMARY KEY(fight_id,side))"
            )
            out.executemany(
                "INSERT INTO source_names VALUES (?,?,?)",
                src.execute("SELECT fight_id,side,fighter FROM base.participants"),
            )
        src.rollback()


def connect_staged(db, path):
    for i, (bucket, filename) in enumerate(LOGICAL.items()):
        alias = "s" + str(i)
        # Only the freshly staged round archive gets additional local tables and views.
        mode = "rw" if bucket == "round-evidence" else "ro"
        db.execute(
            f"ATTACH DATABASE ? AS {alias}",
            ((path / filename).resolve().as_uri() + "?mode=" + mode,),
        )
        for table, b in BUCKETS.items():
            if b == bucket:
                db.execute(f"CREATE TEMP VIEW stg_{table} AS SELECT * FROM {alias}.{table}")


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def snapshot(db, store):
    info = {}
    payload = {}
    for table, b in BUCKETS.items():
        rows = db.execute(f"SELECT * FROM stg_{table} ORDER BY 1,2,3")
        fields = [d[0] for d in rows.description]
        raw = b"".join(encoded(dict(zip(fields, row))) for row in rows)
        data = gzip.compress(raw, compresslevel=6, mtime=0)
        info[table] = dict(bucket=b, rows=raw.count(b"\n"), sha256=hashlib.sha256(data).hexdigest())
        payload[table] = data
    release = hashlib.sha256(encoded(info)).hexdigest()
    prefix = f"v1/releases/{release}/"
    for name, data in payload.items():
        info[name]["key"] = prefix + name + ".jsonl.gz"
        file = store / info[name]["bucket"] / info[name]["key"]
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    manifest = dict(release_id=release, tables=info)
    (store / "all-fights" / prefix / "manifest.json").write_bytes(encoded(manifest))
    return manifest
