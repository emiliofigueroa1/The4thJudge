// Presentation-only fixtures. A missing measurement must never look like an observed zero.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { accuracy, clock, values, scores, biggestGap } from '../lib/analytics.mjs';
import { family } from '../lib/animation.mjs';
for (const [input, output] of [
  [0, '0:00'],
  [59, '0:59'],
  [60, '1:00'],
  [305, '5:05'],
  [900, '15:00'],
  [null, '—'],
  [-5, '—'],
  [2.5, '—'],
]) {
  test('clock for ' + input, () => assert.equal(clock(input), output));
}
for (const [a, b, out] of [
  [0, 0, '—'],
  [0, 10, '0%'],
  [3, 3, '100%'],
  [2, 3, '67%'],
  [null, 7, '—'],
  [4, 3, '—'],
  [-1, 2, '—'],
  [2, Infinity, '—'],
]) {
  test('accuracy for ' + a + ' of ' + b, () => assert.equal(accuracy(a, b), out));
}
const row = (round_no, hits = 3) => ({ side: 1, round_no, significant_landed: hits, total_landed: 4 });
const totals = (rounds) => values({ end_round: 2, rounds })[0];
test('whole bout sums', () => assert.equal(totals([row(1), row(2)]).significant_landed, 6));
test('other excludes significant', () => assert.equal(totals([row(1), row(2)]).other_landed, 2));
test('missing second round', () => assert.equal(totals([row(1)]).total_landed, null));
test('duplicate round', () => assert.equal(totals([row(1), row(1)]).total_landed, null));
test('out-of-range round', () => assert.equal(totals([row(1), row(3)]).total_landed, null));
test('missing value does not zero out the opponent', () =>
  assert.equal(totals([row(1), row(2, null)]).significant_landed, null));
test('impossible negative other strikes suppressed', () =>
  assert.equal(totals([row(1, 8), row(2)]).other_landed, null));
test('no saved score', () => assert.deepEqual(scores({}, 1), [null, null]));
test('no category lead when data absent', () => assert.equal(biggestGap([{}, {}]), undefined));
for (const [kind, technique, expected] of [
  ['decision', 'split', 'scramble'],
  ['knockout', 'knee', 'kick'],
  ['knockout', 'head kick', 'kick'],
  ['knockout', 'elbow', 'elbow'],
  ['knockout', 'punch', 'strike'],
  ['knockout', 'Doctor stoppage', 'stoppage'],
  ['knockout', 'retirement', 'stoppage'],
  ['submission', 'arm triangle', 'hold'],
  ['submission', 'triangle', 'triangle'],
  ['submission', 'rear naked choke', 'back'],
  ['submission', 'kimura', 'lock'],
  ['submission', 'unknown', 'hold'],
])
  test('replay label for ' + technique, () => assert.equal(family(kind, technique), expected));
