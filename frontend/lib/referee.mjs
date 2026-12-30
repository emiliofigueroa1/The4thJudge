import { insideArm } from './choreography.mjs';

// Original official, facing the camera. Coordinates run up from the canvas floor.
const outline = '#090819',
  black = '#10111f',
  seam = '#34374c',
  rim = '#656c85';
const skin = '#d38960',
  light = '#ffc38b',
  shade = '#934b3c';

export function drawReferee(ctx, middle, floor, scene, sign, rect, block, line) {
  const { entrance, reach } = scene.referee;
  const step = Math.sin(entrance * 4 * Math.PI);
  const scale = 0.65 + 0.35 * entrance;
  ctx.save();
  ctx.globalAlpha = Math.min(1, entrance * 4);
  ctx.translate(middle, floor - 20 * (1 - entrance));
  ctx.scale(scale * sign, scale);
  block(-16, -2, 33, 6, '#09061799', 2);

  // Mirror the limbs in local space. The hand targets stay in stage space.
  function leg(dir) {
    ctx.save();
    ctx.scale(dir, 1);
    const foot = Math.max(0, step * dir) * 4;
    const x = 7 + entrance * 2;
    line(5, -24, x, -5 - foot, 11, outline);
    line(5, -24, x, -5 - foot, 9, black);
    line(3, -20, x - 2, -5 - foot, 2, seam);
    line(9, -22, x + 4, -8 - foot, 1, rim);
    rect(x - 4, -10 - foot, 7, 2, '#222439');
    block(x - 5, -6 - foot, 14, 7, outline, 2);
    rect(x - 3, -5 - foot, 9, 3, '#202034');
    rect(x + 2, -5 - foot, 4, 1, rim);
    rect(x - 4, -1 - foot, 12, 1, '#474765');
    ctx.restore();
  }
  leg(-1);
  leg(1);
  ctx.translate(0, -1.5 * Math.abs(step));

  function arm(dir, fighter) {
    ctx.save();
    ctx.scale(dir, 1);
    const hand = insideArm(fighter.raise);
    const wrist = Math.abs(fighter.x) - hand.wristX;
    const x = 13 + (wrist - 13) * reach;
    const y = -20 - step * dir * 4 + (hand.wristY + 20) * reach;
    const ex = 16 + 5 * fighter.raise;
    const ey = -31 - 17 * fighter.raise;
    for (const [width, color] of [
      [8, outline],
      [6, shade],
      [4, skin],
    ]) {
      line(10, -40, ex, ey, width, color);
      line(ex, ey, x, y, width, color);
    }
    line(ex, ey - 1, x, y - 1, 2, light);
    // Short sleeves and a narrow stitched cuff.
    const sleeveX = 10 + (ex - 10) * 0.62,
      sleeveY = -40 + (ey + 40) * 0.62;
    line(9, -41, sleeveX, sleeveY, 11, outline);
    line(9, -41, sleeveX, sleeveY, 9, '#26293a');
    line(10, -44, sleeveX + 1, sleeveY - 3, 1, rim);
    line(sleeveX, sleeveY, sleeveX + 1, sleeveY, 6, black);
    // Closed black glove around the wrist, below the exposed fist.
    block(x - 5, y - 4, 10, 9, outline, 2);
    block(x - 4, y - 3, 8, 7, '#25273b', 2);
    rect(x - 2, y - 3, 5, 1, rim);
    rect(x - 4, y, 7, 3, black);
    rect(x - 3, y - 1, 3, 2, seam);
    ctx.restore();
  }
  arm(-1, scene.lead);
  arm(1, scene.rival);

  // Fitted polo, collar, button placket and belt.
  block(-12, -46, 25, 19, outline, 3);
  block(-11, -45, 23, 17, '#25283b', 2);
  rect(-10, -41, 20, 15, black);
  rect(-9, -30, 19, 5, '#1d2032');
  rect(-9, -39, 2, 11, seam);
  rect(8, -40, 1, 10, seam);
  rect(-9, -45, 18, 1, rim);
  rect(-10, -27, 21, 3, outline);
  rect(-2, -27, 5, 3, rim);
  rect(-1, -26, 3, 1, black);
  rect(-4, -49, 9, 6, shade);
  for (const dir of [-1, 1]) {
    line(5 * dir, -46, dir, -42, 3, seam);
    line(5 * dir, -46, dir, -42, 1, rim);
  }
  rect(0, -41, 1, 1, '#d9d8e3');
  rect(0, -38, 1, 1, '#d9d8e3');
  rect(4, -40, 4, 2, '#d7b56a');

  // Face, sideburns and a neat, short haircut.
  block(-9, -64, 19, 19, outline, 4);
  block(-7, -60, 15, 14, shade, 3);
  block(-6, -60, 12, 13, skin, 2);
  rect(-4, -59, 8, 9, light);
  rect(-8, -56, 2, 5, skin);
  rect(7, -56, 2, 5, shade);
  rect(-1, -54, 2, 4, skin);
  rect(-1, -52, 2, 1, shade);
  for (const eye of [-5, 2]) {
    rect(eye, -57, 4, 1, outline);
    rect(eye, -55, 4, 2, '#fff0ce');
    rect(eye + 1, -55, 2, 2, outline);
  }
  rect(-3, -50, 7, 1, outline);
  rect(-1, -48, 3, 1, shade);
  block(-8, -65, 17, 7, outline, 2);
  rect(-8, -61, 2, 6, black);
  rect(7, -61, 2, 6, black);
  rect(-6, -64, 11, 2, seam);
  rect(-4, -64, 5, 1, rim);
  rect(4, -62, 3, 1, seam);
  ctx.restore();
}
