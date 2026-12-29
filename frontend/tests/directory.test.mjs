// Use the same archive projection as the two screens. No test needs a portrait or a network call.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { archive, portrait } from '../lib/archive.mjs';
import { career } from '../lib/profiles.mjs';
const get = (p) => archive(new URLSearchParams(p));
const list = (p) => get({ directory: 1, ...p });

test('directory browses beyond 50 names in appearance order', () => {
  const a = list(),
    b = list({ offset: a.limit });
  assert.ok(a.total > 50);
  assert.equal(a.items.length, a.limit);
  const rows = [...a.items, ...b.items];
  assert.equal(new Set(rows.map((f) => f.id)).size, rows.length);
  assert.ok(rows.every((f, i) => i === 0 || f.appearances <= rows[i - 1].appearances));
});
test('nickname search includes the same fighter as name search', () => {
  const f = list({ q: 'Max Holloway' }).items[0];
  assert.ok(list({ q: 'blessed' }).items.some((x) => x.id === f.id));
});
test('apostrophe variants return the same matches', () => {
  assert.deepEqual(list({ q: 'O’Malley' }), list({ q: 'omalley' }));
});
test('SQL metacharacters are literal search text', () => assert.equal(list({ q: '%_' }).total, 0));
test('invalid page offsets are rejected', () => assert.equal(list({ offset: '-1' }), null));
test('a division filter selects appearances without erasing career fights', () => {
  const opts = { q: 'Max Holloway' };
  const f = list(opts).items[0];
  assert.deepEqual(f, list({ ...opts, division: 'Lightweight' }).items[0]);
  assert.equal(list({ ...opts, division: 'Flyweight' }).total, 0);
  assert.equal(f.primary, 'Featherweight');
});
test('rows and linked profiles agree on career records and newest results', () => {
  for (const row of list().items) {
    const f = get({ profile: row.id });
    assert.deepEqual(f.record, row.record);
    assert.deepEqual(
      row.form,
      f.events.slice(0, 5).map((e) => e.result),
    );
    assert.deepEqual(f.wins, row.wins);
    assert.equal(
      Object.values(f.wins).reduce((a, b) => a + b),
      f.record.W,
    );
    assert.equal(f.events.length, row.appearances);
    assert.equal(
      Object.values(row.record).reduce((a, b) => a + b),
      row.appearances,
    );
  }
});
test('no contests stay separate and draws are not wins', () => {
  const result = career(['D', 'NC', 'L'].map((result) => ({ result, method: 'Decision - Majority' })));
  assert.deepEqual(result.record, { W: 0, L: 1, D: 1, NC: 1 });
  assert.equal(result.wins.decision, 0);
});
test('doctor stoppages count once and DQs are other wins', () => {
  const result = career(
    ["TKO - Doctor's Stoppage", 'DQ', 'Submission', 'Decision - Split'].map((method) => ({
      result: 'W',
      method,
    })),
  );
  assert.deepEqual(result.wins, { knockout: 1, submission: 1, decision: 1, other: 1 });
});
test('profiles, corner records and directory entries never return a fighter image', () => {
  const [f] = list().items;
  assert.equal(portrait(f.id), null);
  for (const item of [f, get({ profile: f.id }), ...get({ id: '5c3c4bcc6c746ca0' }).sides])
    assert.ok(!item.photo);
});
