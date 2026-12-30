// Test with aggregate counters only. No visitor records or real votes are used.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DatabaseSync } from 'node:sqlite';
import { findReplays, replayCache } from '../lib/top-fights.mjs';
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const today = Date.UTC(2026, 3, 12),
  day = 86400000,
  hour = 3600000;
const id = (n) => n.toString(16).padStart(16, '0');
function seed(db) {
  db.exec(`CREATE TABLE fight_views (hour INTEGER, fight TEXT, n INTEGER);
 CREATE TABLE fighters(fighter_id INTEGER,name TEXT);
 CREATE TABLE participants(fight_id TEXT,side INTEGER,fighter_id INTEGER);
 CREATE TABLE fights(fight_id TEXT,decision INTEGER,method TEXT,date TEXT);
 INSERT INTO fighters VALUES (1,'Red'),(2,'Blue');`);
  for (let i = 1; i < 10; i++) {
    db.prepare("INSERT INTO fights VALUES (?,?,?,'2025-01-01')").run(
      id(i),
      Number(i > 2),
      i === 1 ? 'Submission' : 'KO/TKO',
    );
    db.prepare('INSERT INTO participants VALUES (?,1,1),(?,2,2)').run(id(i), id(i));
  }
}
function board(t) {
  const db = new DatabaseSync(':memory:');
  t.after(() => db.close());
  seed(db);
  return {
    count: (fighter, n, slot = today) =>
      db.prepare('INSERT INTO fight_views VALUES (?,?,?)').run(slot, id(fighter), n),
    read: () => findReplays(db, db, today + hour),
  };
}
test('empty site returns no made-up rows', (t) => assert.deepEqual(board(t).read(), []));
test('below threshold', (t) => {
  const b = board(t);
  b.count(1, 4);
  assert.deepEqual(b.read(), []);
});
test('aggregate across UTC hours', (t) => {
  const b = board(t);
  b.count(2, 3);
  b.count(2, 2, today - hour);
  assert.equal(b.read()[0].id, id(2));
});
test('no future buckets', (t) => {
  const b = board(t);
  b.count(1, 8, today + 2 * hour);
  assert.deepEqual(b.read(), []);
});
test('seventh UTC day counts', (t) => {
  const b = board(t);
  b.count(1, 6, today - 6 * day);
  assert.equal(b.read().length, 1);
});
test('eighth day excluded', (t) => {
  const b = board(t);
  b.count(1, 6, today - 6 * day - hour);
  assert.deepEqual(b.read(), []);
});
test('ties are stable', (t) => {
  const b = board(t);
  b.count(2, 8);
  b.count(1, 8);
  assert.equal(b.read()[0].id, id(1));
});
test('rank capped at five', (t) => {
  const b = board(t);
  for (let i = 1; i < 9; i++) b.count(i, i + 5);
  assert.deepEqual(
    b.read().map((f) => f.id),
    [8, 7, 6, 5, 4].map(id),
  );
});
test('stale fight dropped', (t) => {
  const b = board(t);
  b.count(14, 99);
  assert.deepEqual(b.read(), []);
});
test('stale leaders cannot hide qualifying replays after an archive change', (t) => {
  const b = board(t);
  for (let i = 10; i < 35; i++) b.count(i, 100);
  for (let i = 1; i <= 6; i++) b.count(i, i + 4);
  assert.deepEqual(
    b.read().map((row) => row.id),
    [6, 5, 4, 3, 2].map(id),
  );
});
test('limited public fields only', (t) => {
  const b = board(t);
  b.count(1, 9);
  assert.deepEqual({ ...b.read()[0] }, { id: id(1), date: '2025-01-01', red: 'Red', blue: 'Blue' });
});
test('read cache expires after one minute', (t) => {
  const root = mkdtempSync(join(tmpdir(), 'replay-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  let now = today;
  const load = replayCache(root, () => now);
  assert.deepEqual(load(), []);
  const folder = join(root, 'public/operations');
  mkdirSync(folder, { recursive: true });
  const source = new DatabaseSync(join(root, 'serving.sqlite'));
  seed(source);
  source.close();
  const totals = new DatabaseSync(join(folder, 'ops.sqlite'));
  seed(totals);
  t.after(() => totals.close());
  assert.deepEqual(load(), []);
  totals.prepare('INSERT INTO fight_views VALUES (?,?,5)').run(now, id(2));
  assert.deepEqual(load(), []);
  now += 60000;
  assert.equal(load().length, 1);
});
