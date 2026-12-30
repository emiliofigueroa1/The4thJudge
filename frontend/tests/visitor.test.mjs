// Compare server projections on the same completed bout. Query strings cannot unlock research.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { archive } from '../lib/archive.mjs';
const request = (options, research = false) => archive(new URLSearchParams(options), { research });
const id = '5c3c4bcc6c746ca0';
const publicFight = request({ id }),
  lab = request({ id }, true);
test('visitor gets final verdict', () => assert.deepEqual(publicFight.verdict, lab.verdict));
test('round totals preserved', () => assert.deepEqual(publicFight.scores, lab.scores));
test('official judges preserved', () => assert.deepEqual(publicFight.judgeRounds, lab.judgeRounds));
test('public rounds exclude earned points', () =>
  assert.ok(publicFight.rounds.every((r) => !Object.hasOwn(r, 'earned'))));
test('no sensitivity in visitor data', () => assert.ok(!Object.hasOwn(publicFight, 'analysis')));
test('query cannot opt in', () =>
  assert.deepEqual(request({ id, research: true, developer: true }), publicFight));
test('lab can inspect recorded influence', () => assert.ok(lab.analysis.leverage.length > 0));
test('lab can inspect per-factor points', () =>
  assert.equal(Object.keys(lab.rounds[0].earned).length, 6));
test('cross-method total reconciles', () =>
  assert.equal(
    request({ kind: 'all' }).total,
    ['decision', 'submission', 'knockout'].reduce((sum, kind) => sum + request({ kind }).total, 0),
  ));
test('one event search finds multiple methods', () =>
  assert.ok(new Set(request({ kind: 'all', q: 'UFC 300:' }).items.map((r) => r.method)).size > 1));
test('whitespace and punctuation normalize', () =>
  assert.deepEqual(
    request({ kind: 'all', q: '  Yan  vs.   O’Malley ' }),
    request({ kind: 'all', q: 'Omalley vs Yan' }),
  ));
test('literal percent search is not a wildcard', () =>
  assert.equal(request({ kind: 'all', q: '%%%%' }).total, 0));
test('event names with vs are not split', () =>
  assert.ok(request({ kind: 'all', q: 'UFC 280: Oliveira vs.' }).total > 0));
test('full card titles find the entire event even when the matchup comes first', () => {
  for (const [q, count] of [
    ['Noche UFC: Lopes vs. Silva', 12],
    ['Ortiz vs Shamrock 3: The Final Chapter', 9],
  ]) {
    const first = request({ kind: 'all', q });
    const next = request({ kind: 'all', q, offset: 10 });
    const rows = [...first.items, ...next.items];
    assert.equal(first.total, count, q);
    assert.equal(rows.length, first.total);
    assert.ok(rows.every((fight) => fight.event === q));
    const decisions = rows.filter((fight) => fight.method.startsWith('Decision'));
    assert.equal(request({ q }).total, decisions.length);
  }
});
test('unknown type rejected', () => assert.equal(request({ kind: 'toString' }), null));
test('malformed pagination rejected', () => assert.equal(request({ offset: '4garbage' }), null));
test('negative offset rejected', () => assert.equal(request({ offset: -1 }), null));
test('latest ranking year follows snapshot', () => {
  const r = request({ year: 'latest' });
  assert.equal(r.latestYear, Number(r.through.slice(0, 4)));
  assert.deepEqual(r, request({ year: r.latestYear }));
});
test('empty year rejected', () => assert.equal(request({ year: '' }), null));
test('future ranking year rejected', () => assert.equal(request({ year: 9999 }), null));
test('earliest ranking board honors cutoff', () =>
  assert.equal(request({ year: 2012 }).through, '2012-12-31'));
test('no provisional fighters', () =>
  assert.ok(request({ year: 'latest' }).items.every((row) => row.n >= 3)));
test('no catchweight board', () =>
  assert.ok(request({ year: 'latest' }).items.every((row) => row.division !== 'Other')));
test('ranks consecutive across every division', () => {
  const prev = new Map();
  for (const r of request({ year: 'latest' }).items) {
    assert.equal(r.rank, (prev.get(r.division) || 0) + 1);
    prev.set(r.division, r.rank);
  }
});
test('scores descend per pool', () => {
  const prev = new Map();
  for (const r of request({ year: 'latest' }).items) {
    assert.ok(r.rating <= (prev.get(r.division) ?? Infinity));
    prev.set(r.division, r.rating);
  }
});
test('strict year syntax', () => assert.equal(request({ year: '02022' }), null));
test('no local review or account metadata in ranking board', () =>
  assert.deepEqual(Object.keys(request({ year: 2022 }).items[0]).sort(), [
    'division',
    'n',
    'name',
    'rank',
    'rating',
  ]));
