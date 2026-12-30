// Fixture counts are intentionally out of order so the chart must use round and corner IDs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { strikeRounds } from '../lib/analytics.mjs';
import { archive } from '../lib/archive.mjs';
const round = (round_no, side, significant_landed) => ({ round_no, side, significant_landed });
const plot = (...rounds) => strikeRounds({ rounds, end_round: 2 });
test('all rounds use one peak and stay in corner order', () => {
  const data = plot(round(2, 1, 2), round(1, 2, 8), round(1, 1, 4), round(2, 2, 0));
  assert.deepEqual(
    data.map((pair) => pair.map((x) => x.percent)),
    [
      [50, 100],
      [25, 0],
    ],
  );
});
test('unreported strikes are distinct from zero', () => {
  assert.deepEqual(plot(round(1, 1, 0))[0], [
    { count: 0, percent: 0 },
    { count: null, percent: 0 },
  ]);
});
test('an incomplete round does not hide other rounds', () => {
  assert.equal(plot(round(2, 2, 18))[1][1].count, 18);
});
test('duplicate records do not double a bar', () => {
  assert.equal(plot(round(1, 1, 8), round(1, 1, 8))[0][0].count, null);
});
test('profile includes only published descriptive career measures', () => {
  const { averages, events } = archive(new URLSearchParams({ profile: '150ff4cc642270b9' }));
  assert.deepEqual(Object.keys(averages).sort(), [
    'bouts',
    'control_per_15',
    'significant_accuracy',
    'significant_landed_per_minute',
    'takedowns_per_15',
  ]);
  assert.equal(averages.bouts, events.length);
  assert.ok(events.some((row) => row.method === 'KO/TKO'));
  assert.ok(averages.significant_accuracy > 0 && averages.significant_accuracy <= 1);
  assert.ok(averages.significant_landed_per_minute > 0);
});
