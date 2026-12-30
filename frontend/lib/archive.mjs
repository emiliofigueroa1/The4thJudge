import { profile, directory } from './profiles.mjs';
import { publicCredit } from './credits.mjs';
import { DatabaseSync } from 'node:sqlite';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';

const root = path.resolve(process.cwd(), '../runtime');
function using(filename, work) {
  const db = new DatabaseSync(path.join(root, filename), { readOnly: true, allowExtension: false });
  try {
    db.exec('pragma query_only=on;pragma trusted_schema=off');
    return work(db);
  } finally {
    db.close();
  }
}
const filter = {
  decision: 'f.decision=1',
  knockout: "f.method IN ('KO/TKO','TKO - Doctor''s Stoppage')",
  submission: "f.method='Submission'",
};
function list(db, params) {
  const kind = params.get('kind') || 'decision';
  // A disagreement is a filtered decision. Keep its replay and scorecard type unchanged.
  const all = kind === 'all';
  const disagreements = kind === 'disagreement';
  if (!all && !disagreements && !Object.hasOwn(filter, kind)) return null;
  const query = (params.get('q') || '').trim().slice(0, 90).replace(/['’]/g, '').replace(/\s+/g, ' ');
  const division = params.get('division')?.slice(0, 48);
  const rawOffset = params.get('offset') || '0';
  if (!/^\d{1,5}$/.test(rawOffset) || Number(rawOffset) > 50000) return null;
  const offset = Number(rawOffset);
  const clauses = [
      all
        ? '(' + Object.values(filter).join(' OR ') + ')'
        : disagreements
          ? filter.decision
          : filter[kind],
    ],
    args = [];
  if (disagreements) {
    // Match the replay banner, including winner versus draw in either direction.
    // Filter before counting and pagination so search and page totals remain correct.
    clauses.push(`EXISTS (
      SELECT 1 FROM verdicts v WHERE v.fight_id=f.fight_id
      AND v.winner_side <> CASE
        WHEN a.result='W' THEN 1 WHEN b.result='W' THEN 2
        WHEN a.result='D' AND b.result='D' THEN 0 END
    )`);
  }
  if (division) {
    clauses.push('f.division=?');
    args.push(division);
  }
  if (query) {
    // Only literal column names from this module are interpolated. Search values are bound separately.
    const contains = (column) => `instr(lower(replace(replace(${column},char(39),''),'’','')),lower(?))`;
    const redName = contains('x.name'),
      blueName = contains('y.name'),
      eventName = contains('f.event');
    const pair = query.split(/\s+vs\.?\s+/i);
    // A colon marks an event title, including cards that put the matchup first.
    if (pair.length === 2 && !query.includes(':') && !/^ufc /i.test(query)) {
      clauses.push(`((${redName} and ${blueName}) or (${redName} and ${blueName}))`);
      args.push(...pair, pair[1], pair[0]);
    } else {
      clauses.push(`(${redName} or ${blueName} or ${eventName} or f.fight_id=?)`);
      args.push(query, query, query, query);
    }
  }
  const sql =
    ' FROM fights f JOIN participants a ON f.fight_id=a.fight_id AND a.side=1 JOIN participants b ON f.fight_id=b.fight_id AND b.side=2 JOIN fighters x ON a.fighter_id=x.fighter_id JOIN fighters y ON b.fighter_id=y.fighter_id WHERE ' +
    clauses.join(' AND ');
  const total = db.prepare('SELECT count(*) AS n' + sql).get(...args).n;
  const items = db
    .prepare(
      'SELECT f.fight_id id,f.date,f.event,f.division,f.method,x.name red,y.name blue' +
        sql +
        ' ORDER BY f.date DESC,f.fight_id LIMIT 10 OFFSET ?',
    )
    .all(...args, offset);
  return { items, total, offset };
}
function publicMedia() {
  const info = path.join(root, 'arcade/media.json');
  let media = {};
  try {
    media = JSON.parse(readFileSync(info, 'utf8')) ?? {};
  } catch {
    /* An optional country or source reference may be missing. */
  }
  return media;
}
function mediaFor(id, media) {
  const m = media[id] || {};
  return {
    country: m.country || null,
    code: m.code || null,
    ...publicCredit(id, m, path.join(root, 'arcade/portraits')),
  };
}
const metrics = [
  'submission_attempts',
  ...['significant', 'total', 'takedowns', 'head', 'body', 'leg', 'distance', 'clinch', 'ground'].map(
    (key) => key + '_attempted',
  ),
  'significant_landed',
  'total_landed',
  'knockdowns',
  'takedowns_landed',
  'reversals',
  'control_seconds',
  'head_landed',
  'body_landed',
  'leg_landed',
  'distance_landed',
  'clinch_landed',
  'ground_landed',
];
function fight(db, id, version, research) {
  if (!/^[a-f0-9]{16}$/.test(id)) return null;
  const f = db
    .prepare(
      'SELECT fight_id id,event,event_id,date,division,method,end_time,end_round,referee,decision FROM fights f WHERE fight_id=? AND (' +
        Object.values(filter).join(' OR ') +
        ')',
    )
    .get(id);
  if (!f) return null;
  f.kind = f.decision ? 'decision' : f.method === 'Submission' ? 'submission' : 'knockout';
  const media = publicMedia();
  f.sides = db
    .prepare(
      `SELECT p.side,p.fighter_id id,x.name,p.result,
 sum(h.result='W') w,sum(h.result='L') l,sum(h.result='D') d,sum(h.result='NC') nc
 FROM participants p JOIN fighters x USING(fighter_id)
 JOIN participants h ON p.fighter_id=h.fighter_id JOIN fights t ON h.fight_id=t.fight_id
 WHERE p.fight_id=? AND t.date<=?
 GROUP BY p.side ORDER BY p.side`,
    )
    .all(id, f.date)
    .map((s) => ({ ...s, ...mediaFor(s.id, media) }));
  if (f.sides.length !== 2) throw Error('Missing corner');
  f.official = f.sides.find((s) => s.result === 'W')?.side || 0;
  const projection =
    'SELECT side,round_no,seconds,' +
    metrics.join(',') +
    ' FROM rounds WHERE fight_id=? ORDER BY round_no,side';
  if (f.decision) {
    f.verdict = db
      .prepare('SELECT rounds_a,rounds_b,ties,winner_side FROM verdicts WHERE fight_id=?')
      .get(id);
    f.scores = db
      .prepare('SELECT side,round_no,score FROM scores WHERE fight_id=? ORDER BY round_no,side')
      .all(id);
    f.rounds = db.prepare(projection).all(id);
    // Older snapshots can still show raw counts without claiming the new scoring rule.
    if (
      research &&
      db.prepare("SELECT 1 FROM sqlite_master WHERE type='table' AND name='round_credits'").get()
    ) {
      const rows = db
        .prepare(
          'SELECT round_no,side,factor,points FROM round_credits WHERE fight_id=? ORDER BY round_no,side,factor',
        )
        .all(id);
      for (const round of f.rounds) {
        round.earned = Object.fromEntries(
          rows
            .filter((r) => r.round_no === round.round_no && r.side === round.side)
            .map((r) => [r.factor, r.points]),
        );
      }
    }
    const evidence = JSON.parse(
      db.prepare('SELECT report FROM card_checks WHERE fight_id=?').get(id)?.report || '{}',
    );
    f.judges = db
      .prepare(
        'SELECT judge,sum(first) first_total,sum(second) second_total FROM judge_rounds WHERE fight_id=? GROUP BY judge ORDER BY judge',
      )
      .all(id);
    if (!f.judges.length) f.judges = evidence.totals || [];
    f.judgeRounds = db
      .prepare(
        'SELECT judge,round_no,first,second FROM judge_rounds WHERE fight_id=? ORDER BY judge,round_no',
      )
      .all(id);
    f.evidence = { status: evidence.status, links: evidence.links || {} };
  } else {
    // Use round records from the exact same published snapshot as the fight.
    if (!/^[a-f0-9]{64}$/.test(version)) throw Error('Unknown release');
    f.rounds = using('builds/' + version + '/data/rounds.sqlite', (r) => r.prepare(projection).all(id));
    // Technique is supplementary. A newer feed must agree with the published bout.
    const src = 'feeds/all_fights.sqlite';
    f.technique = null;
    if (existsSync(path.join(root, src))) {
      const match = using(src, (r) =>
        r
          .prepare(
            `SELECT f.details FROM fights f
      JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
      JOIN participants b ON b.fight_id=f.fight_id AND b.side=2
      WHERE f.fight_id=? AND f.event_id=? AND f.method=? AND f.end_round=? AND f.end_time=?
      AND a.fighter_id=? AND b.fighter_id=? AND a.result=? AND b.result=?`,
          )
          .get(
            id,
            f.event_id,
            f.method,
            f.end_round,
            f.end_time,
            ...f.sides.map((x) => x.id),
            ...f.sides.map((x) => x.result),
          ),
      );
      f.technique =
        match?.details
          ?.trim()
          .replace(/^to(?=[A-Z])/, '')
          .replace(/([a-z])([A-Z])/g, '$1 · $2') || null;
    }
  }
  // Older archives can still be replayed without the interaction analysis.
  const ready =
    research &&
    db
      .prepare(
        "SELECT count(*) n FROM sqlite_master WHERE type='table' AND name IN ('round_context','round_response','round_leverage')",
      )
      .get().n === 3;
  if (ready) {
    f.analysis = {
      context: db
        .prepare(
          'SELECT round_no,side,n,produced,faced,volume,conversion FROM round_context WHERE fight_id=? ORDER BY round_no,side',
        )
        .all(id),
      response: db
        .prepare(
          'SELECT round_no,side,exposure,threshold,observed,starting,following,n,mean_change,min_change,max_change FROM round_response WHERE fight_id=? ORDER BY round_no,side,exposure',
        )
        .all(id),
      leverage: db
        .prepare(
          'SELECT round_no,side,factor,units,last_point,round_change,fight_change FROM round_leverage WHERE fight_id=? ORDER BY round_no,side,factor',
        )
        .all(id),
    };
  }
  return f;
}
function board(db, year, latest) {
  if (!Number.isInteger(year) || year < 2012 || year > Number(latest.slice(0, 4))) return null;
  const through = year === Number(latest.slice(0, 4)) ? latest : year + '-12-31';
  const items = db
    .prepare(
      `WITH h AS(
 SELECT e.division,e.fighter_id,e.after rating,
 sum(p.result!='NC') OVER(PARTITION BY e.division,e.fighter_id) n,
 row_number() OVER(PARTITION BY e.division,e.fighter_id ORDER BY f.date DESC,f.fight_id DESC) seq
 FROM history e JOIN fights f USING(fight_id) JOIN participants p USING(fight_id,fighter_id)
 WHERE f.date<=? AND e.division!='Other'),
 r AS(SELECT *,row_number() OVER(PARTITION BY division ORDER BY rating DESC,fighter_id) rank
 FROM h WHERE seq=1 AND n>=3)
 SELECT division,rank,name,rating,n FROM r JOIN fighters USING(fighter_id)
 WHERE rank<=15 ORDER BY division,rank`,
    )
    .all(through);
  return { items, through, latestYear: Number(latest.slice(0, 4)) };
}
export function archive(params, { research = false } = {}) {
  return using('serving.sqlite', (db) => {
    const meta = Object.fromEntries(
      db
        .prepare('SELECT key,value FROM metadata')
        .all()
        .map((r) => [r.key, r.value]),
    );
    if (params.has('profile')) {
      const media = publicMedia();
      return profile(db, params.get('profile'), (id) => mediaFor(id, media));
    }
    if (params.has('directory')) return directory(db, params);
    if (params.has('id')) return fight(db, params.get('id'), meta.release_id, research);
    if (params.has('year')) {
      const year = params.get('year');
      if (year !== 'latest' && !/^\d{4}$/.test(year)) return null;
      return board(
        db,
        Number(year === 'latest' ? meta.latest_event.slice(0, 4) : year),
        meta.latest_event,
      );
    }
    return list(db, params);
  });
}

// Keep the existing photo route closed, including requests for previously cached IDs.
export function portrait() {
  return null;
}
