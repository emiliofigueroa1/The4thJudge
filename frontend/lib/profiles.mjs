// Derive both pages from the same archive. An appearance counts even if the
// outcome was later overturned. NC stays separate from the W–L–D record.
const PAGE_SIZE = 12;
export function career(events) {
  const record = { W: 0, L: 0, D: 0, NC: 0 };
  const wins = { knockout: 0, submission: 0, decision: 0, other: 0 };
  const divisions = new Map();
  for (const { result, method, division } of events) {
    divisions.set(division, (divisions.get(division) || 0) + 1);
    if (Object.hasOwn(record, result)) record[result]++;
    if (result !== 'W') continue;
    if (method === 'KO/TKO' || method.startsWith('TKO - Doctor')) wins.knockout++;
    else if (method === 'Submission') wins.submission++;
    else if (method.startsWith('Decision')) wins.decision++;
    else wins.other++;
  }
  // Input is newest first. A tie in appearance counts favors the most recent division.
  const primary = [...divisions].sort((a, b) => b[1] - a[1])[0]?.[0];
  return { record, wins, primary, form: events.slice(0, 5).map((e) => e.result) };
}

export function directory(db, params) {
  const raw = params.get('offset') || '0';
  if (!/^\d{1,5}$/.test(raw)) return null;
  const offset = Number(raw);
  const text = (params.get('q') || '').trim().slice(0, 60).replace(/['’]/g, '').toLowerCase();
  const division = (params.get('division') || '').slice(0, 48);
  // Filter on any appearance, but always return full career numbers, including finishes.
  const rows = db
    .prepare(
      `
    SELECT f.fighter_id id, f.name, f.nickname, count(*) appearances, count(*) OVER () total
    FROM fighters f JOIN participants p USING(fighter_id) JOIN fights b USING(fight_id)
    WHERE instr(lower(replace(replace(f.name, '''',''),'’','')),?) OR
          instr(lower(replace(replace(f.nickname, '''',''),'’','')),?)
    GROUP BY f.fighter_id
    HAVING ?='' OR max(b.division=?)
    ORDER BY appearances DESC, f.name, f.fighter_id
    LIMIT ? OFFSET ?`,
    )
    .all(text, text, division, division, PAGE_SIZE, offset);
  const total = rows[0]?.total || 0;
  const byId = new Map(rows.map(({ id }) => [id, []]));
  if (rows.length) {
    const slots = rows.map(() => '?').join(',');
    const events = db
      .prepare(
        `
      SELECT p.fighter_id, p.result, b.method, b.division
      FROM participants p JOIN fights b USING(fight_id)
      WHERE p.fighter_id IN (${slots}) ORDER BY b.date DESC,b.fight_id`,
      )
      .all(...byId.keys());
    for (const e of events) byId.get(e.fighter_id).push(e);
  }
  const items = rows.map(({ id, name, nickname, appearances }) => ({
    id,
    name,
    nickname,
    appearances,
    ...career(byId.get(id)),
  }));
  return { items, total, offset, limit: PAGE_SIZE };
}
export function profile(db, id, metadata) {
  if (!/^[0-9a-f]{16}$/.test(id)) return null;
  const f = db
    .prepare('SELECT fighter_id id,name,nickname,stance,height,reach FROM fighters WHERE fighter_id=?')
    .get(id);
  if (!f) return null;
  // Read the engine's time-weighted ALL row once. A short finish contributes
  // only its measured seconds. Keep model output out of this public projection.
  const averages =
    db
      .prepare(
        `SELECT bouts, significant_landed_per_minute, significant_accuracy,
              takedowns_per_15, control_per_15
       FROM careers WHERE fighter_id=? AND division='ALL'`,
      )
      .get(id) ?? null;
  const pools = db
    .prepare(
      "SELECT rank,division,rating,bouts FROM ratings WHERE fighter_id=? ORDER BY division='ALL' DESC,bouts DESC",
    )
    .all(id);
  const events = db
    .prepare(
      `SELECT f.fight_id id,date,event,f.division,method,p.result,x.name opponent
    FROM participants p JOIN fights f USING(fight_id) JOIN participants o ON o.fight_id=f.fight_id AND p.side!=o.side
    JOIN fighters x ON x.fighter_id=o.fighter_id WHERE p.fighter_id=? ORDER BY date DESC,f.fight_id`,
    )
    .all(id);
  return { ...f, ...metadata(id), averages, pools, events, ...career(events) };
}
