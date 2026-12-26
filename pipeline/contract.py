"""Shared table contract. No model weights in the serving projection."""

from pathlib import Path
import os, re

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runtime"
# Resolve source files relative to the checkout on any developer's machine.
SOURCE = Path(os.environ.get("JUDGE_SOURCE", ROOT)).expanduser().resolve()
BUCKETS = {
    "fighters": "all-fights",
    "fights": "all-fights",
    "participants": "all-fights",
    "decisions": "decisions",
    "judge_rounds": "decisions",
    "rounds": "round-evidence",
}
METRICS = ["knockdowns", "submission_attempts", "reversals", "control_seconds"] + [
    field + "_" + unit
    for field in (
        "significant",
        "total",
        "takedowns",
        "head",
        "body",
        "leg",
        "distance",
        "clinch",
        "ground",
    )
    for unit in ("landed", "attempted")
]
TABLES = {
    "fighters": "fighter_id TEXT PRIMARY KEY,name TEXT,nickname TEXT,dob TEXT,height TEXT,reach TEXT,stance TEXT",
    "fights": "fight_id TEXT PRIMARY KEY,event_id TEXT,event TEXT,date TEXT,division TEXT,method TEXT,end_round INTEGER,end_time TEXT,referee TEXT,decision INTEGER",
    "participants": "fight_id TEXT,side INTEGER,fighter_id TEXT,result TEXT,PRIMARY KEY(fight_id,side)",
    "decisions": "fight_id TEXT PRIMARY KEY,method TEXT,winner_side INTEGER,cards_available INTEGER",
    "judge_rounds": "fight_id TEXT,judge TEXT,round_no INTEGER,first INTEGER,second INTEGER,source TEXT,PRIMARY KEY(fight_id,judge,round_no)",
    "rounds": "fight_id TEXT,side INTEGER,round_no INTEGER,seconds INTEGER,audit_status TEXT,"
    + ",".join(m + " INTEGER" for m in METRICS)
    + ",PRIMARY KEY(fight_id,side,round_no)",
}
JAVA = [
    "fight_id",
    "date",
    "division",
    "method",
    "round_no",
    "seconds",
    "side",
    "fighter_id",
    "result",
] + METRICS
OUTPUTS = {
    "scores": "fight_id TEXT,round_no INTEGER,side INTEGER,fighter_id TEXT,score REAL,PRIMARY KEY(fight_id,round_no,side)",
    "round_credits": "fight_id TEXT,round_no INTEGER,side INTEGER,factor TEXT,points REAL NOT NULL CHECK(points BETWEEN 0 AND 100),PRIMARY KEY(fight_id,round_no,side,factor)",
    "round_context": "fight_id TEXT,round_no INTEGER,side INTEGER,n INTEGER NOT NULL,produced REAL,faced REAL,volume REAL,conversion REAL,PRIMARY KEY(fight_id,round_no,side)",
    "round_response": "fight_id TEXT,round_no INTEGER,side INTEGER,exposure TEXT,threshold INTEGER,observed INTEGER,starting INTEGER,following INTEGER,n INTEGER,mean_change REAL,min_change REAL,max_change REAL,PRIMARY KEY(fight_id,round_no,side,exposure)",
    "round_leverage": "fight_id TEXT,round_no INTEGER,side INTEGER,factor TEXT,units INTEGER,last_point REAL,round_change INTEGER,fight_change INTEGER,PRIMARY KEY(fight_id,round_no,side,factor)",
    "verdicts": "fight_id TEXT PRIMARY KEY,rounds_a INTEGER,rounds_b INTEGER,ties INTEGER,winner_side INTEGER",
    "ratings": "fighter_id TEXT,division TEXT,rating REAL,bouts INTEGER,provisional INTEGER,rank INTEGER,PRIMARY KEY(fighter_id,division)",
    "history": "fight_id TEXT,fighter_id TEXT,division TEXT,before REAL,after REAL,PRIMARY KEY(fight_id,fighter_id,division)",
    "careers": "fighter_id TEXT,division TEXT,bouts INTEGER,seconds INTEGER,performance REAL,significant_landed_per_minute REAL,significant_accuracy REAL,takedowns_per_15 REAL,knockdowns_per_15 REAL,control_per_15 REAL,PRIMARY KEY(fighter_id,division)",
    "division_stats": "division TEXT,metric TEXT,n INTEGER,mean REAL,p25 REAL,median REAL,p75 REAL,PRIMARY KEY(division,metric)",
}
DIVISIONS = [
    "Flyweight",
    "Bantamweight",
    "Featherweight",
    "Lightweight",
    "Welterweight",
    "Middleweight",
    "Light Heavyweight",
    "Heavyweight",
    "Women's Strawweight",
    "Women's Flyweight",
    "Women's Bantamweight",
    "Women's Featherweight",
]
DIVISIONS.sort(key=len, reverse=True)


def canonical(label):
    label = (label or "").replace("’", "'")
    for d in DIVISIONS:
        if re.search(r"\b" + re.escape(d) + r"\b", label or "", re.I):
            return d
    return "Other"


def seconds(fmt, end, clock, rnd):
    """Elapsed time for a completed round. Older fights can have nonstandard schedules."""
    if not 1 <= rnd <= end:
        raise ValueError("Round outside bout")
    if rnd == end:
        if not re.fullmatch(r"[0-9]+:[0-5][0-9]", clock or ""):
            raise ValueError("Invalid elapsed time")
        m, s = map(int, clock.split(":"))
        return m * 60 + s
    lengths = re.findall(r"[0-9]+", (fmt or "").split("(")[-1])
    if len(lengths) < rnd or int(lengths[rnd - 1]) == 0:
        raise ValueError("Missing round duration")
    return 60 * int(lengths[rnd - 1])


def columns(db, table):
    return [r[1] for r in db.execute(f"pragma table_info({table})")]


def ensure(condition, message):
    if not condition:
        raise ValueError(message)
