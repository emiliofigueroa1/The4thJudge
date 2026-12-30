// Sample the same clock as the canvas. These are fictional poses, never inputs to judging.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { duration, replayFrame } from '../lib/choreography.mjs';

const frame = (ms, style = 'scramble', winner = 1) => replayFrame(ms, style, winner);
test('both fighters advance on the first step', () => {
  assert.ok(frame(120).lead.x > frame(0).lead.x);
  assert.ok(frame(120).rival.x < frame(0).rival.x);
});
test('lead jab reaches contact in the first half second', () => {
  assert.equal(frame(320).lead.jab, 1);
  assert.ok(frame(320).impact);
  assert.ok(frame(380).rival.lean < 0);
});
test('each corner counters before the scramble', () => {
  assert.equal(frame(535).rival.cross, 1);
  assert.equal(frame(765).lead.cross, 1);
  assert.equal(frame(987).rival.jab, 1);
});
test('the scramble clears before the result', () => {
  assert.equal(frame(987).dust, 0);
  assert.ok(frame(1250).dust > 0);
  assert.equal(frame(1580).dust, 0);
});
for (const style of ['kick', 'elbow', 'strike']) {
  test(style + ' has a distinct final movement before the fall', () => {
    const contact = frame(1300, style);
    assert.equal(contact.lead[style === 'strike' ? 'cross' : style], 1);
    assert.equal(contact.rival.fall, 0);
    assert.equal(frame(1700, style).rival.fall, 1);
  });
}
for (const style of ['back', 'lock', 'triangle', 'hold']) {
  test(style + ' settles, taps and releases', () => {
    assert.equal(frame(1170, style).lead.grab, 1);
    assert.equal(frame(1250, style).rival.tap, 1);
    assert.equal(frame(1430, style).rival.tap, 1);
    assert.equal(frame(1430, style).tap, 1);
    assert.equal(frame(1800, style).lead.grab, 0);
  });
}
test('a stoppage has a medical signal and no finishing blow', () => {
  const f = frame(1300, 'stoppage');
  assert.equal(f.stop, 1);
  assert.equal(f.impact, null);
});
test('a drawn decision keeps both corners standing', () => {
  for (let t = 0; t <= duration + 900; t += 16) {
    const f = frame(t, 'decision', 0);
    assert.equal(f.lead.cheer, 0);
    assert.equal(f.rival.fall, 0);
  }
});
test('the result starts where the exchange ends for either winner', () => {
  for (const style of [
    'strike',
    'kick',
    'elbow',
    'stoppage',
    'back',
    'triangle',
    'lock',
    'hold',
    'scramble',
  ]) {
    for (const winner of [1, 2]) {
      const before = frame(duration - 1, style, winner),
        after = frame(duration, style, winner);
      for (const key of ['lead', 'rival']) {
        for (const field of Object.keys(after[key]))
          assert.ok(
            Math.abs(before[key][field] - after[key][field]) < 0.05,
            style + ' ' + key + ' ' + field,
          );
      }
    }
  }
});
test('reduced motion holds a static result', () => {
  assert.deepEqual(replayFrame(duration, 'kick', 2, true), replayFrame(duration + 235, 'kick', 2, true));
});
