import { test } from 'node:test';
import assert from 'node:assert/strict';
import { archive, portrait } from '../lib/archive.mjs';
import { paint, family, duration } from '../lib/animation.mjs';
const get = (p) => archive(new URLSearchParams(p));
const yan = '5c3c4bcc6c746ca0';
test('Each archive has its own matches, with stable pagination', () => {
  const cases = { decision: 4145, knockout: 2930, submission: 1724 };
  for (const [kind, n] of Object.entries(cases)) {
    const first = get({ kind }),
      second = get({ kind, offset: 10 });
    assert.ok(first.total >= n);
    assert.equal(new Set([...first.items, ...second.items].map((x) => x.id)).size, 20);
    assert.equal(get({ id: first.items[0].id }).kind, kind);
  }
});
test('Name search accepts apostrophe variations and either order', () => {
  for (const q of ["Yan vs O'Malley", 'OMalley vs.  Yan', 'Yan VS O’Malley'])
    assert.ok(get({ q }).items.some((f) => f.id === yan));
  assert.equal(get({ division: 'Heavyweight', q: 'Yan vs OMalley' }).total, 0);
});
test('Yan and O’Malley have independent official and model results', () => {
  const f = get({ id: yan });
  assert.equal(f.official, 2);
  assert.deepEqual([f.verdict.rounds_a, f.verdict.rounds_b, f.verdict.winner_side], [2, 1, 1]);
  assert.equal(f.scores.length, 6);
  assert.equal(f.judges.length, 3);
  assert.equal(f.rounds.length, 6);
  assert.ok(f.scores.every((r) => r.score >= 0 && r.score <= 100));
  assert.equal(f.sides[0].w, 8);
  assert.equal(f.sides[1].nc, 1);
});
test('Draw handling and correct side order for the reviewed Yan panel', () => {
  assert.equal(get({ id: '3bd789bcfb12368d' }).verdict.winner_side, 0);
  const f = get({ id: 'e262f5e588b149a6' });
  assert.equal(f.sides[f.official - 1].name, 'Petr Yan');
  assert.equal(f.evidence.status, 'sheet_reviewed');
  assert.equal(f.judgeRounds.length, 15);
});
test('Finish time, technique, round data and no scoring or judge sheets for finishes', () => {
  const f = get({ id: 'cf5e8f98159c3971' });
  assert.deepEqual([f.end_round, f.end_time, f.official, f.rounds.length], [5, '4:59', 2, 10]);
  assert.match(f.technique, /punch/i);
  const sub = get({ id: '3eea92e7f26fb05b' });
  assert.equal(family(sub.kind, sub.technique), 'back');
  for (const item of [f, sub])
    for (const col of ['verdict', 'scores', 'judges', 'judgeRounds']) assert.ok(!(col in item));
});
test('Historical rankings are capped at 15 per pool with a date cutoff', () => {
  for (const year of [2012, 2026]) {
    const board = get({ year });
    assert.ok(board.through.startsWith(String(year)));
    assert.equal(board.items.filter((x) => x.division === 'ALL').length, 15);
    assert.ok(board.items.every((x) => x.rank <= 15 && x.n >= 3));
  }
});
test('Unsupported queries and paths are rejected', () => {
  for (const p of [{ year: 2003 }, { id: 'nope' }, { kind: 'unknown' }]) assert.equal(get(p), null);
  assert.equal(portrait('../serving.sqlite'), null);
});
test('Decision, stoppage, strike and hold families draw in both directions', () => {
  const cases = [
    ['decision', '', 'scramble'],
    ['knockout', "TKO - Doctor's Stoppage", 'stoppage'],
    ['knockout', 'kick', 'kick'],
    ['knockout', 'elbow', 'elbow'],
    ['knockout', 'punch', 'strike'],
    ['submission', 'rear naked choke', 'back'],
    ['submission', 'triangle', 'triangle'],
    ['submission', 'armbar', 'lock'],
    ['submission', 'arm triangle', 'hold'],
  ];
  let depth = 0,
    draws = 0;
  function check(...args) {
    assert.ok(args.every(Number.isFinite));
  }
  const ctx = {
    canvas: { width: 184, height: 88 },
    save() {
      depth++;
    },
    restore() {
      depth--;
    },
    fillRect(...args) {
      check(...args);
      draws++;
    },
    translate: check,
    rotate: check,
    scale: check,
    clearRect: check,
    fillText() {},
  };
  for (const [kind, tech, mode] of cases) {
    assert.equal(family(kind, tech), mode);
    for (const win of [0, 1, 2])
      for (const t of [-100, 500, 845, 1390, 2100, 2670, duration, duration + 330]) {
        draws = 0;
        paint(ctx, t, mode, win, win === 2, t === duration);
        assert.equal(depth, 0);
        assert.ok(draws > 0);
      }
  }
});
