import { DatabaseSync } from 'node:sqlite';
import { existsSync } from 'node:fs';
import { join, resolve } from 'node:path';

const DAY = 86_400_000;
const MINIMUM = 5;
function read(file, work) {
  const db = new DatabaseSync(file, { readOnly: true, allowExtension: false });
  try {
    db.exec('PRAGMA trusted_schema=OFF; PRAGMA query_only=ON; PRAGMA busy_timeout=300');
    return work(db);
  } finally {
    db.close();
  }
}

// Only pre-counted replay views qualify. No ballots, visitor IDs, counts or dashboard data leave here.
export function findReplays(totals, archive, now) {
  const start = Math.floor(now / DAY) * DAY - 6 * DAY;
  // An archive update can retire any number of IDs. Stop at five playable replays.
  const ranked = totals
    .prepare(
      `SELECT fight FROM fight_views WHERE hour BETWEEN ? AND ?
    GROUP BY fight HAVING SUM(n) >= ? ORDER BY SUM(n) DESC, fight`,
    )
    .iterate(start, now, MINIMUM);
  const find = archive.prepare(`SELECT f.fight_id id,f.date, x.name red,y.name blue
    FROM fights f JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
    JOIN participants b ON b.fight_id=f.fight_id AND b.side=2
    JOIN fighters x ON x.fighter_id=a.fighter_id JOIN fighters y ON y.fighter_id=b.fighter_id
    WHERE f.fight_id=? AND (f.decision=1 OR f.method IN ('KO/TKO','TKO - Doctor''s Stoppage','Submission'))`);
  const rows = [];
  for (const { fight } of ranked) {
    if (!/^[a-f0-9]{16}$/.test(fight)) continue;
    const row = find.get(fight);
    if (row) rows.push(row);
    if (rows.length === 5) break;
  }
  return rows;
}

export function replayCache(root, clock = Date.now) {
  const db = join(root, 'public/operations/ops.sqlite');
  let cached,
    expires = 0;
  return () => {
    const now = clock();
    if (cached && now < expires) return cached;
    if (!existsSync(db)) return [];
    cached = read(db, (totals) =>
      read(join(root, 'serving.sqlite'), (archive) => findReplays(totals, archive, now)),
    );
    expires = Math.min(now + 60_000, (Math.floor(now / DAY) + 1) * DAY);
    return cached;
  };
}
export const topReplays = replayCache(resolve('../runtime'));
