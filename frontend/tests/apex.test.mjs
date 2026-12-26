import { DatabaseSync } from 'node:sqlite';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { apex, recordReview, isLocal } from '../lib/apex.mjs';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
const temp = (fn) => {
  const dir = mkdtempSync(join(tmpdir(), 'apex-test-'));
  try {
    fn(
      (p = {}) => apex(new URLSearchParams(p), dir),
      (v) => recordReview(v, dir),
    );
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
};
test('Apex validates inputs and all six factors reproduce the published snapshot', () =>
  temp((get) => {
    const lab = get(),
      release = lab.release;
    assert.equal(lab.summary.length, 126);
    const base = lab.summary.find((x) => x.mask === 63 && x.phase === 'archive');
    // Cross-check the live release, not a fixed December event count.
    const db = new DatabaseSync('../runtime/serving.sqlite', { readOnly: true });
    try {
      const totals = db
        .prepare(
          "SELECT count(*) n,sum(v.winner_side=case when p.result='W' then 1 when p.result='L' then 2 else 0 end) hits from verdicts v join participants p using(fight_id) where p.side=1",
        )
        .get();
      const sensitive = db
        .prepare(
          "select count(distinct fight_id) n from round_leverage where fight_change=1 and factor!='control_seconds'",
        )
        .get().n;
      assert.deepEqual(
        [base.n, base.hits, base.sensitive, base.changed],
        [totals.n, totals.hits, sensitive, 0],
      );
    } finally {
      db.close();
    }
    for (const r of lab.summary) {
      assert.equal(r.hits - r.base, r.resolved - r.introduced);
      assert.ok(r.changed >= r.resolved + r.introduced);
    }
    const q = { release, mask: 31, phase: 'archive', filter: 'changed' };
    assert.equal(
      get(q).total,
      lab.summary.find((r) => r.phase === q.phase && r.mask === q.mask).changed,
    );
    assert.equal(get({ ...q, offset: 8 }).cases.length, Math.min(8, Math.max(0, get(q).total - 8)));
    for (const invalid of [
      { offset: -1 },
      { phase: 'bad' },
      { mask: 64 },
      { filter: 'toString' },
      { release: 'stale' },
    ])
      assert.equal(get({ ...q, ...invalid }), null);
    assert.equal(get({ ...q, phase: 'forward' }).years[0].label, '2018');
    assert.equal(lab.intervals.filter((x) => x.kind === 'event').length, 7);
  }));
test('Approval requires the exact snapshot, explicit confirmation, a note and the current revision', () =>
  temp((get, write) => {
    const lab = get(),
      item = lab.alerts[0].id;
    const record = {
      kind: 'review',
      item,
      release: lab.release,
      status: 'approved',
      confirm: true,
      note: 'Test only',
      previous: 0,
    };
    for (const invalid of [
      { confirm: false },
      { note: '   ' },
      { release: 'stale' },
      { item: 'config-99' },
      { status: 'published' },
    ])
      assert.throws(() => write({ ...record, ...invalid }));
    assert.ok(write(record));
    assert.throws(() => write(record));
    assert.equal(get({ badge: 1 }).count, lab.alerts.length - 1);
    assert.ok(write({ ...record, previous: get().reviews[0].stamp, status: 'pending' }));
    assert.equal(get({ badge: 1 }).count, lab.alerts.length);
  }));
test('Blind cases hide identities and outcomes until a complete ballot is locked', () =>
  temp((get, write) => {
    const { release, blindCount } = get();
    assert.equal(blindCount, 100);
    const { rounds } = get({ release, case: 1 });
    for (const row of rounds)
      for (const field of ['result', 'fighter_id', 'fight_id', 'side', 'official', 'model', 'name'])
        assert.ok(!(field in row));
    const ballot = {
      release,
      kind: 'ballot',
      reviewer: 'test',
      id: 1,
      votes: 'A'.repeat(rounds.length / 2),
      confidence: 'Medium',
    };
    assert.throws(() => write({ ...ballot, votes: '' }));
    assert.ok(write(ballot));
    assert.throws(() => write({ ...ballot, reviewer: 'TEST' }));
    assert.equal(get().ballots[0].choice, 'A');
    assert.ok(write({ ...ballot, reviewer: 'other', votes: '?'.repeat(rounds.length / 2) }));
    assert.equal(get().ballots[1].choice, 'Unsure');
  }));
test('Only same-origin loopback reviews are accepted', () => {
  const h = { host: '127.0.0.1:3005', origin: 'http://127.0.0.1:3005', 'sec-fetch-site': 'same-origin' };
  assert.ok(isLocal(new Headers(h), true));
  for (const change of [{ origin: '' }, { host: 'example.com' }, { 'sec-fetch-site': 'cross-site' }])
    assert.equal(isLocal(new Headers({ ...h, ...change }), true), false);
});

// A review belongs to one release and a real experiment. No fixture uses the user's review desk.
for (const [name, patch] of [
  ['absent release', { release: null }],
  ['out of range', { item: 'config-64' }],
  ['empty mask', { item: 'config-0' }],
  ['invalid decision', { status: 'deployed' }],
  ['blank note', { note: ' ' }],
  ['oversized note', { note: 'x'.repeat(501) }],
  ['missing confirmation', { confirm: false }],
  ['unknown action', { kind: 'publish' }],
  ['noninteger revision', { previous: 0.5 }],
  ['stale revision', { previous: 1 }],
])
  test('review rejects ' + name, () =>
    temp((get, write) => {
      const { release } = get();
      assert.throws(() =>
        write({
          release,
          kind: 'review',
          item: 'config-1',
          status: 'approved',
          note: 'Fixture',
          confirm: true,
          previous: 0,
          ...patch,
        }),
      );
      assert.equal(get().reviews.length, 0);
    }),
  );
