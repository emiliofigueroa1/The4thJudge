// Separate immutable result cache and mutable review desk. Neither can write to serving.sqlite.
import { DatabaseSync } from 'node:sqlite';
import { mkdirSync, existsSync } from 'node:fs';
import path from 'node:path';
const root = path.resolve(process.cwd(), '../runtime');
function use(file, fn, writable = false) {
  const db = new DatabaseSync(file, { readOnly: !writable, allowExtension: false });
  try {
    db.exec('PRAGMA trusted_schema=OFF;PRAGMA busy_timeout=3000;');
    if (!writable) db.exec('PRAGMA query_only=ON');
    return fn(db);
  } finally {
    db.close();
  }
}
function openLab(work) {
  return use(path.join(root, 'serving.sqlite'), (live) => {
    const release = live.prepare("SELECT value FROM metadata WHERE key='release_id'").get()?.value;
    if (!/^[a-f0-9]{64}$/.test(release)) throw Error('No release');
    return use(path.join(root, 'builds', release, 'apex.sqlite'), (lab) => {
      if (lab.prepare('SELECT release FROM metadata').get().release !== release)
        throw Error('Cache mismatch');
      return work(live, lab, release);
    });
  });
}
export function isLocal(headers, write = false) {
  const host = headers.get('host') || '',
    origin = headers.get('origin'),
    site = headers.get('sec-fetch-site');
  return (
    /^(localhost|127[.]0[.]0[.]1)(:\d+)?$/.test(host) &&
    (write || origin ? origin === 'http://' + host : true) &&
    (write ? site === 'same-origin' : !site || ['none', 'same-origin'].includes(site))
  );
}
const desk = path.join(root, 'apex-state');
function readDesk(release, dir = desk) {
  const f = path.join(dir, 'review.sqlite');
  if (!existsSync(f)) return { reviews: [], ballots: [] };
  return use(f, (db) => ({
    reviews: db
      .prepare('SELECT item,status,note,stamp FROM reviews WHERE release=? ORDER BY stamp DESC')
      .all(release),
    ballots: db
      .prepare(
        'SELECT case_no,reviewer,votes,confidence,stamp FROM ballots WHERE release=? ORDER BY stamp',
      )
      .all(release),
  }));
}
function blind(live, lab, id) {
  const b = lab.prepare('SELECT * FROM blind WHERE id=?').get(id);
  if (!b) throw Error('Invalid case');
  const rounds = live
    .prepare(
      'SELECT round_no,side,seconds,significant_landed,total_landed,knockdowns,takedowns_landed,control_seconds,reversals,head_landed,leg_landed,body_landed FROM rounds WHERE fight_id=? ORDER BY round_no,side',
    )
    .all(b.fight_id);
  return rounds
    .map(({ side, ...row }) => ({ ...row, corner: side === b.first_side ? 'A' : 'B' }))
    .sort((a, b) => a.round_no - b.round_no || a.corner.localeCompare(b.corner));
}
function auditBallots(lab, ballots) {
  const stmt = lab.prepare(
    "SELECT first_side,side,official FROM blind JOIN cases_meta USING(fight_id) JOIN calls USING(fight_id) WHERE id=? AND phase='archive' AND mask=63",
  );
  return ballots.map((row) => {
    const { first_side, side, official } = stmt.get(row.case_no);
    const corner = (x) => (x === 0 ? 'Tie' : x === first_side ? 'A' : 'B');
    const total = Array.from(row.votes).reduce((d, c) => d + (c === 'A' ? 1 : c === 'B' ? -1 : 0), 0);
    const choice = row.votes.includes('?') ? 'Unsure' : total > 0 ? 'A' : total < 0 ? 'B' : 'Tie';
    return { ...row, choice, model: corner(side), official: corner(official) };
  });
}
export function apex(p, dir = desk) {
  return openLab((live, lab, release) => {
    if (p.has('case')) {
      if (p.get('release') !== release) return null;
      const id = Number(p.get('case'));
      if (!Number.isInteger(id) || id < 1 || id > 100) return null;
      return { id, rounds: blind(live, lab, id) };
    }
    if (p.has('mask')) {
      const mask = Number(p.get('mask')),
        phase = p.get('phase'),
        offset = Number(p.get('offset') || 0),
        filter = p.get('filter');
      if (
        p.get('release') !== release ||
        !Number.isInteger(mask) ||
        mask < 1 ||
        mask > 63 ||
        !['archive', 'forward'].includes(phase) ||
        !Number.isInteger(offset) ||
        offset < 0 ||
        offset > 100000
      )
        return null;
      const from = ' FROM calls JOIN cases_meta USING(fight_id) WHERE phase=? AND mask=? ';
      const groups = (key) =>
        lab
          .prepare(
            'SELECT ' +
              key +
              ' label,count(*) n,sum(side=official) hits,sum(baseline=official) base,sum(sensitive) sensitive,sum(matched) matched,sum(cards) cards ' +
              from +
              ' GROUP BY 1 ORDER BY 1',
          )
          .all(phase, mask);
      const options = {
        sensitive: 'sensitive=1',
        changed: 'side!=baseline',
        resolved: 'baseline!=official AND side=official',
        introduced: 'side!=official AND baseline=official',
      };
      if (!Object.hasOwn(options, filter)) return null;
      const where = from + ' AND ' + options[filter];
      return {
        mask,
        phase,
        filter,
        offset,
        years: groups('substr(day,1,4)'),
        divisions: groups('division'),
        methods: groups('method'),
        total: lab.prepare('SELECT count(*) n' + where).get(phase, mask).n,
        cases: lab
          .prepare(
            'SELECT fight_id,day,division,red,blue,side,baseline,official,sensitive' +
              where +
              ' ORDER BY day DESC,fight_id LIMIT 8 OFFSET ?',
          )
          .all(phase, mask, offset),
      };
    }
    const { reviews, ballots } = readDesk(release, dir);
    const alerts = lab
      .prepare(
        "SELECT * FROM alerts ORDER BY CASE kind WHEN 'sensitivity' THEN 0 WHEN 'evidence' THEN 1 ELSE 2 END,n DESC,id",
      )
      .all();
    if (p.has('badge'))
      return {
        release,
        count: alerts.filter((a) => !reviews.some((r) => r.item === a.id && r.status !== 'pending'))
          .length,
      };
    return {
      release,
      latest: live.prepare("SELECT value FROM metadata WHERE key='latest_event'").get().value,
      summary: lab.prepare('SELECT * FROM summary ORDER BY phase,mask').all(),
      intervals: lab.prepare('SELECT * FROM intervals ORDER BY kind,item').all(),
      blindCount: lab.prepare('SELECT count(*) n FROM blind').get().n,
      alerts,
      reviews,
      ballots: auditBallots(lab, ballots),
    };
  });
}
// Only the local server action calls this function. File paths and SQL stay server-side.
export function recordReview(input, dir = desk) {
  return openLab((live, lab, release) => {
    if (input?.release !== release) throw Error('Stale snapshot');
    const ballot = input.kind === 'ballot';
    if (ballot) {
      if (
        !Number.isInteger(input.id) ||
        typeof input.reviewer !== 'string' ||
        !/^[A-Za-z0-9_-]{1,24}$/.test(input.reviewer) ||
        !['Low', 'Medium', 'High'].includes(input.confidence) ||
        typeof input.votes !== 'string' ||
        !/^[ABT?]+$/.test(input.votes) ||
        input.votes.length !== blind(live, lab, input.id).length / 2
      )
        throw Error('Invalid ballot');
    } else {
      if (
        input.kind !== 'review' ||
        typeof input.item !== 'string' ||
        !['pending', 'approved', 'retest', 'rejected'].includes(input.status) ||
        typeof input.note !== 'string' ||
        input.note.length > 500 ||
        !Number.isInteger(input.previous) ||
        (!lab.prepare('SELECT 1 FROM alerts WHERE id=?').get(input.item) &&
          !/^config-([1-9]|[1-5][0-9]|6[0-3])$/.test(input.item)) ||
        (input.status === 'approved' && (!input.note.trim() || input.confirm !== true))
      )
        throw Error('Invalid review');
    }
    mkdirSync(dir, { recursive: true, mode: 0o700 });
    return use(
      path.join(dir, 'review.sqlite'),
      (db) => {
        db.exec(`CREATE TABLE IF NOT EXISTS reviews(release TEXT,item TEXT,status TEXT,note TEXT,stamp INTEGER,PRIMARY KEY(release,item));
    CREATE TABLE IF NOT EXISTS log(release TEXT,item TEXT,status TEXT,note TEXT,stamp INTEGER);
    CREATE TABLE IF NOT EXISTS ballots(release TEXT,case_no INTEGER,reviewer TEXT COLLATE NOCASE,votes TEXT,confidence TEXT,stamp INTEGER,PRIMARY KEY(release,case_no,reviewer)); BEGIN IMMEDIATE;`);
        if (ballot) {
          db.prepare('INSERT INTO ballots VALUES (?,?,?,?,?,?)').run(
            release,
            input.id,
            input.reviewer,
            input.votes,
            input.confidence,
            Date.now(),
          );
        } else {
          const previous =
            db.prepare('SELECT stamp FROM reviews WHERE release=? AND item=?').get(release, input.item)
              ?.stamp ?? 0;
          if (previous !== input.previous) throw Error('Review has changed');
          const row = [
            release,
            input.item,
            input.status,
            input.note.trim(),
            Math.max(Date.now(), previous + 1),
          ];
          db.prepare('INSERT OR REPLACE INTO reviews VALUES (?,?,?,?,?)').run(...row);
          db.prepare('INSERT INTO log VALUES (?,?,?,?,?)').run(...row);
        }
        db.exec('COMMIT');
        return true;
      },
      true,
    );
  });
}
