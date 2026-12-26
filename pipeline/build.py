"""Build a complete private release. The last valid API database survives every failed rebuild."""

from contextlib import closing, contextmanager
from pathlib import Path
import argparse, csv, fcntl, hashlib, json, os, re, shutil, sqlite3, subprocess, tempfile, time
from .contract import ROOT, RUN, SOURCE, OUTPUTS, JAVA, METRICS, columns, ensure
from .prepare import prepare, connect_staged, snapshot
from .credentials import initialize
from . import stat_archives, apex


def project(db, path):
    # Offline mirror of the two portable dbt models. Only resolve simple, local model names.
    for name in ("eligible_fights", "fct_java_input"):
        sql = (ROOT / "warehouse" / "models" / (name + ".sql")).read_text()
        sql = re.sub(r"\{\{\s*ref\('([a-z_]+)'\)\s*\}\}", r"\1", sql)
        ensure("{" not in sql, "Unsupported template in " + name)
        db.execute(f"CREATE TEMP TABLE {name} AS " + sql)
    ensure(columns(db, "fct_java_input") == JAVA, "Unexpected dbt output contract")
    ensure(
        db.execute("select count(*) from eligible_fights").fetchone()[0] > 0, "No complete fights"
    )
    query = "SELECT * FROM fct_java_input ORDER BY date,fight_id,round_no,side"
    with path.open("w", newline="") as stream:
        rows = csv.writer(
            stream, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None
        )
        rows.writerow(JAVA)
        rows.writerows(db.execute(query))


def java_bin(tool):
    if os.environ.get("JAVA_HOME"):
        return str(Path(os.environ["JAVA_HOME"]) / "bin" / tool)
    local = SOURCE / ".runtime" / "bin" / tool
    return str(local) if local.exists() else tool


def engine(where, timing):
    classes = where / "classes"
    classes.mkdir()
    with timing("Compile Java"):
        subprocess.run(
            [
                java_bin("javac"),
                "-encoding",
                "UTF-8",
                "-d",
                str(classes),
                *map(str, sorted((ROOT / "engine").glob("*.java"))),
            ],
            check=True,
            timeout=120,
        )
    with timing("Java engines"):
        subprocess.run(
            [
                java_bin("java"),
                "-cp",
                str(classes),
                "Main",
                str(where / "input.tsv"),
                str(where / "private"),
            ],
            check=True,
            timeout=240,
        )


def read_tsv(db, folder, table):
    db.execute(f"create table {table}({OUTPUTS[table]})")
    names = columns(db, table)
    with (folder / (table + ".tsv")).open() as fp:
        data = csv.reader(fp, delimiter="\t", quoting=csv.QUOTE_NONE)
        ensure(next(data) == names, "Unexpected output for " + table)

        def clean():
            for row in data:
                ensure(len(row) == len(names), "TSV width mismatch in " + table)
                if table == "scores" and row[1] == "0":
                    continue
                yield tuple(v if v else None for v in row)

        db.executemany(f"insert into {table} values ({','.join('?' for _ in names)})", clean())


def publish(db, folder, identifier):
    # Expose only the projection below. Only earned points leave the scorer. Keep training rows and parameters private.
    for name in OUTPUTS:
        read_tsv(db, folder, name)
    for name in ("fights", "participants", "judge_rounds"):
        db.execute(
            f"CREATE TABLE {name} AS SELECT s.* FROM stg_{name} s JOIN eligible_fights USING(fight_id)"
        )
    db.execute(
        "CREATE TABLE card_checks AS SELECT s.* FROM s1.card_checks s JOIN eligible_fights USING(fight_id)"
    )
    db.execute("CREATE UNIQUE INDEX ix_card_checks ON card_checks(fight_id)")
    db.execute(
        "CREATE TABLE fighters AS SELECT f.* FROM stg_fighters f WHERE fighter_id IN (SELECT fighter_id FROM participants)"
    )
    db.execute(
        "CREATE TABLE rounds AS SELECT r.fight_id,r.side,r.round_no,r.seconds,"
        + ",".join("r." + m for m in METRICS)
        + " FROM stg_rounds r JOIN verdicts USING(fight_id)"
    )
    for table, fields in [
        ("fights", "fight_id"),
        ("fighters", "fighter_id"),
        ("participants", "fight_id,side"),
        ("rounds", "fight_id,side,round_no"),
        ("judge_rounds", "fight_id,judge,round_no"),
    ]:
        db.execute(f"CREATE UNIQUE INDEX ix_{table} ON {table}({fields})")
    db.execute("CREATE INDEX ix_career ON participants(fighter_id,fight_id)")
    db.execute("CREATE INDEX ix_date ON fights(decision,date)")
    db.execute("CREATE INDEX ix_history ON history(fighter_id,division)")
    db.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT)")
    latest = db.execute("select max(date) from fights").fetchone()[0]
    db.executemany(
        "INSERT INTO metadata VALUES (?,?)", [("release_id", identifier), ("latest_event", latest)]
    )
    checks = {
        "Missing evidence status": "SELECT 1 FROM verdicts LEFT JOIN card_checks USING(fight_id) WHERE report IS NULL",
        "Missing profiles": "SELECT 1 FROM participants p LEFT JOIN fighters f USING(fighter_id) WHERE f.name IS NULL",
        "Unexpected verdict": "SELECT 1 FROM fights LEFT JOIN verdicts v USING(fight_id) WHERE (v.fight_id IS NOT NULL)<>decision",
        "Incorrect pair": "SELECT 1 FROM scores s JOIN participants p USING(fight_id,side) WHERE p.fighter_id<>s.fighter_id",
        "Missing round score": "SELECT 1 FROM rounds r LEFT JOIN scores s USING(fight_id,side,round_no) WHERE s.score IS NULL",
        "Round points do not reconcile": """SELECT 1 FROM scores s LEFT JOIN round_credits c USING(fight_id,round_no,side)
            GROUP BY s.fight_id,s.round_no,s.side HAVING count(c.points)=0 OR abs(sum(c.points)-s.score)>1e-8""",
        "Inconsistent strike decomposition": """SELECT 1 FROM round_context c JOIN stg_rounds r USING(fight_id,round_no,side)
            WHERE abs(c.volume+c.conversion+c.produced-r.significant_landed)>1e-8 OR (n<3 AND produced IS NOT NULL)""",
        "Invalid response comparison": """SELECT 1 FROM round_response WHERE observed<threshold OR
            (n<3)<>(mean_change IS NULL) OR mean_change NOT BETWEEN min_change AND max_change""",
        "Invalid scoring threshold": """SELECT 1 FROM round_leverage WHERE units<1 OR last_point < -1e-9
            OR round_change NOT BETWEEN 1 AND units OR fight_change NOT BETWEEN 1 AND units
            OR (fight_change IS NOT NULL AND (round_change IS NULL OR fight_change<round_change))""",
        "Invalid score": 'SELECT 1 FROM scores WHERE typeof(score) NOT IN ("integer","real") OR score NOT BETWEEN 0 AND 100',
        "Unqualified ranking": "SELECT 1 FROM ratings WHERE (provisional=1 OR bouts<3) AND rank IS NOT NULL",
        "Elo omissions": "SELECT 1 FROM participants p LEFT JOIN history h ON h.fight_id=p.fight_id AND h.fighter_id=p.fighter_id AND h.division='ALL' WHERE h.before IS NULL",
    }
    for why, sql in checks.items():
        ensure(not db.execute(sql + " LIMIT 1").fetchone(), why)
    ensure(db.execute("pragma quick_check").fetchone()[0] == "ok", "Database check failed")
    return {
        k: db.execute("select count(*) from " + k).fetchone()[0]
        for k in ("fights", "fighters", "verdicts", "scores", "judge_rounds", "ratings", "history")
    }


def build(source=None, warehouse_input=None):
    if source is None:
        source = RUN / "feeds" if (RUN / "feeds/checks.json").exists() else SOURCE
    os.umask(0o077)
    RUN.mkdir(exist_ok=True, mode=0o700)
    timings = {}

    @contextmanager
    def timer(name):
        t = time.monotonic()
        yield
        timings[name] = round(time.monotonic() - t, 4)

    with (RUN / "build.lock").open("a") as guard, tempfile.TemporaryDirectory(dir=RUN) as tmp:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        initialize()
        work = Path(tmp)
        prepare(source, work / "data", timer)
        with closing(sqlite3.connect((work / "serving.sqlite").as_uri(), uri=True)) as db, db:
            connect_staged(db, work / "data")
            with timer("Package snapshots"):
                manifest = snapshot(db, work / "objects")
            release = manifest["release_id"]
            with timer("SQL projection"):
                project(db, work / "input.tsv")
                if warehouse_input:
                    # Consume a matching release only. Fail closed on a single reordered or altered cell.
                    ensure(
                        warehouse_input.read_bytes() == (work / "input.tsv").read_bytes(),
                        "Warehouse input differs from the current release",
                    )
                    shutil.copyfile(warehouse_input, work / "input.tsv")
            with timer("Statistics archives"):
                archives = stat_archives.materialize(db, work / "data")
            engine(work, timer)
            model = hashlib.sha256(release.encode())
            model.update(Path(stat_archives.__file__).read_bytes())
            model.update(Path(apex.__file__).read_bytes())
            for row in db.execute("SELECT fight_id,side,fighter FROM s2.bout_sides ORDER BY 1,2"):
                model.update(json.dumps(row).encode())
            for row in db.execute("SELECT fight_id,report FROM s1.card_checks ORDER BY 1"):
                model.update(json.dumps(row).encode())
            for f in sorted((ROOT / "engine").glob("*.java")) + sorted(
                (ROOT / "warehouse/models").glob("*.sql")
            ):
                model.update(f.read_bytes())
            build_id = model.hexdigest()
            with timer("Publish checks"):
                counts = publish(db, work / "private", build_id)
            with timer("Apex laboratory"):
                apex.generate(db, work, build_id, java_bin("java"))
        from .evidence_report import write_report

        evidence = write_report(work)
        report = dict(
            release_id=release,
            build_id=build_id,
            counts=counts,
            archives=archives,
            seconds=timings,
            evidence=evidence,
        )
        (work / "report.json").write_text(json.dumps(report, indent=2))
        shutil.rmtree(work / "classes")
        # Preserve complete per-release files and move only a closed, validated DB into service.
        out = RUN / "builds" / build_id
        out.parent.mkdir(exist_ok=True)
        if not out.exists():
            os.replace(work, out)
        else:
            # An identical run verifies determinism without replacing archived evidence.
            for name in [
                "input.tsv",
                "data/rounds.sqlite",
                "data/landed.sqlite",
                *("private/" + p.name for p in (work / "private").glob("*.tsv")),
            ]:
                ensure(
                    (out / name).read_bytes() == (work / name).read_bytes(),
                    "Non-deterministic replay " + name,
                )
            os.replace(work / "apex.sqlite", out / "apex.sqlite")
            candidate = work / "serving.sqlite"
            os.replace(candidate, out / "serving.sqlite")
        # Both archives switch together. Long-running readers can finish on the old build.
        with tempfile.TemporaryDirectory(dir=RUN) as links:
            link = Path(links) / "stats"
            link.symlink_to((out / "data").relative_to(RUN), target_is_directory=True)
            os.replace(link, RUN / "stats")
        for name, src in [("report.json", None), ("serving.sqlite", out / "serving.sqlite")]:
            temp = RUN / ("." + name + ".new")
            if src:
                shutil.copyfile(src, temp)
            else:
                temp.write_text(json.dumps(report, indent=2))
            os.replace(temp, RUN / name)
        print(json.dumps(report, indent=2))
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path)
    parser.add_argument("--warehouse-input", type=Path)
    args = parser.parse_args()
    build(args.source, args.warehouse_input)
