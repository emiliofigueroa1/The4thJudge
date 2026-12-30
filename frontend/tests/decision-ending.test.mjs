// Decisions share the opening exchange with unclassified KOs, never the finish.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { family } from '../lib/animation.mjs';
import { duration, durationFor, insideArm, replayFrame } from '../lib/choreography.mjs';

const style = family('decision', 'Decision - Split');
const end = durationFor(style);
const frame = (time, winner = 1) => replayFrame(time, style, winner);

test('both corners trade and scuffle before the referee appears', () => {
  assert.equal(frame(320).lead.jab, 1);
  assert.equal(frame(535).rival.cross, 1);
  assert.ok(frame(1250).dust > 0);
  assert.equal(frame(1250).referee, undefined);
});
test('the referee approaches after the fighters start separating', () => {
  const start = frame(1450),
    walk = frame(1850),
    finish = frame(end);
  assert.ok(walk.lead.x < start.lead.x && walk.rival.x > start.rival.x);
  assert.ok(walk.referee.entrance > 0 && walk.referee.entrance < 1);
  assert.equal(walk.referee.reach, 0);
  assert.equal(finish.referee.entrance, 1);
});
for (const winner of [1, 2, 0]) {
  test('both fighters remain standing for decision side ' + winner, () => {
    for (let t = 0; t < end + 500; t += 10) {
      const scene = frame(t, winner);
      for (const pose of [scene.lead, scene.rival]) {
        assert.equal(pose.fall, 0);
        assert.equal(pose.cheer, 0);
        if (pose.raise) assert.equal(scene.referee.reach, 1);
      }
    }
  });
  test('only the selected hand is raised for decision side ' + winner, () => {
    const scene = frame(end, winner);
    assert.equal(scene.lead.raise, winner ? 1 : 0);
    assert.equal(scene.rival.raise, 0);
    assert.equal(scene.referee.reach, 1);
    assert.deepEqual(scene, frame(end + 500, winner));
    assert.deepEqual(scene, replayFrame(end, style, winner, true));
  });
}
test('the gloved grip tracks the wrist all the way up', () => {
  let last = Infinity;
  for (let t = 2250; t <= end; t += 10) {
    const arm = insideArm(frame(t).lead.raise);
    assert.ok(arm.wristY <= last);
    assert.ok(
      arm.wristY >= Math.min(arm.elbowY, arm.fistY) && arm.wristY <= Math.max(arm.elbowY, arm.fistY),
    );
    last = arm.wristY;
  }
  assert.ok(last < -55);
});
test('a KO with no named technique still uses the original finish', () => {
  const scene = replayFrame(duration, 'scramble', 1);
  assert.equal(scene.rival.fall, 1);
  assert.equal(scene.referee, undefined);
  assert.equal(durationFor('scramble'), duration);
});
