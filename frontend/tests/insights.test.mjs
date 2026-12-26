import { test } from 'node:test';
import assert from 'node:assert/strict';
import { archive } from '../lib/archive.mjs';
import { values, scores, clock, accuracy, biggestGap } from '../lib/analytics.mjs';
const load = (id) => archive(new URLSearchParams({ id }), { research: true });
test('Decision details use complete round data and saved scores in corner order', () => {
  const f = load('5c3c4bcc6c746ca0');
  const all = values(f),
    first = values(f, 1);
  assert.equal(first[0].significant_landed, 19);
  assert.equal(first[0].other_landed, 9);
  assert.equal(clock(first[0].control_seconds), '1:10');
  assert.equal(biggestGap(first).side, 2);
  assert.equal(biggestGap(first).gap.toFixed(2), '3.77');
  assert.deepEqual(
    scores(f, 1).map((n) => n.toFixed(2)),
    ['34.17', '29.25'],
  );
  for (const r of all) {
    assert.equal(r.significant_landed, r.head_landed + r.body_landed + r.leg_landed);
    assert.equal(
      r.significant_attempted,
      r.distance_attempted + r.clinch_attempted + r.ground_attempted,
    );
    assert.ok(!r.earned);
  }
  assert.equal(
    all[0].significant_landed,
    f.rounds.filter((r) => r.side === 1).reduce((s, r) => s + r.significant_landed, 0),
  );
});
test('Both types of finish have descriptive data only', () => {
  for (const id of ['0bd7e99a90215a2e', 'cf5e8f98159c3971']) {
    const f = load(id);
    assert.equal(biggestGap(values(f, 1)), undefined);
    assert.ok(Number.isFinite(values(f)[0].significant_attempted));
    assert.deepEqual(scores(f, 1), [null, null]);
  }
});
test('Incomplete rounds stay missing and zero attempts do not imply zero percent', () => {
  const f = load('5c3c4bcc6c746ca0');
  f.rounds[0].head_landed = null;
  assert.equal(values(f)[0].head_landed, null);
  f.rounds.shift();
  assert.equal(values(f)[0].total_landed, null);
  assert.equal(values(f, 1)[0].other_landed, null);
  assert.equal(accuracy(0, 0), '—');
  assert.equal(accuracy(0, 3), '0%');
  assert.equal(accuracy(2, 3), '67%');
  assert.equal(clock(null), '—');
});

test('Interaction view keeps the responding fighter separate from the opponent', () => {
  const { analysis } = load('5c3c4bcc6c746ca0');
  const row = analysis.response.find(
    (r) => r.side === 1 && r.round_no === 1 && r.exposure === 'head_landed',
  );
  assert.deepEqual(
    [row.observed, row.starting, row.following, row.n, row.mean_change],
    [13, 19, 24, 3, 14],
  );
  const sparse = analysis.response.find(
    (r) => r.side === 2 && r.round_no === 1 && r.exposure === 'takedowns_landed',
  );
  assert.equal(sparse.n, 1);
  assert.equal(sparse.mean_change, null);
  const lead = analysis.leverage.find(
    (r) => r.side === 1 && r.round_no === 1 && r.factor === 'significant_landed',
  );
  assert.deepEqual([lead.round_change, lead.fight_change], [5, 5]);
  assert.ok(!analysis.response.some((r) => r.round_no === 3));
  assert.ok(analysis.context.every((r) => r.n >= 3 || r.produced === null));
  assert.equal(load('0bd7e99a90215a2e').analysis.leverage.length, 0);
});
