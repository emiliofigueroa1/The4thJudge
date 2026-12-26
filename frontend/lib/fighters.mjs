// Original corner characters. No fighter IDs, portraits or biometric inputs.
const ink = '#130f23';
const palettes = [
  [
    '#731531',
    '#b81a39',
    '#ea2539',
    '#ff5949',
    '#ff9e78',
    '#793638',
    '#bd5940',
    '#ee925c',
    '#ffc181',
    '#ffe5ac',
  ],
  [
    '#182560',
    '#1741a3',
    '#1469e6',
    '#36acff',
    '#92edff',
    '#4b2433',
    '#883d32',
    '#bb6041',
    '#ed9156',
    '#ffc580',
  ],
];

export function drawFighter(ctx, side, x, y, pose, angle, women, t, reduced, rect, block, line) {
  const [deep, fold, cloth, light, edge, shadow, shade, skin, lit, shine] = palettes[side - 1];
  // Horizontal integer spans keep the silhouette sharp on the 184 x 88 stage.
  function polygon(c, ...v) {
    const ys = v.filter((_, i) => i % 2);
    for (let row = Math.min(...ys); row < Math.max(...ys); row++) {
      const hits = [];
      for (let i = 0, j = v.length - 2; i < v.length; j = i, i += 2) {
        const a = v[i + 1],
          b = v[j + 1];
        if (a > row !== b > row) hits.push(Math.round(v[i] + ((v[j] - v[i]) * (row - a)) / (b - a)));
      }
      hits.sort((a, b) => a - b);
      for (let k = 0; k < hits.length; k += 2) rect(hits[k], row, hits[k + 1] - hits[k], 1, c);
    }
  }
  const up = pose === 'cheer',
    kick = pose === 'kick',
    hit = pose === 'hit',
    grab = pose === 'grab',
    down = pose === 'down';
  const cycle = reduced || down ? 0 : Math.sin(t * 0.008 + side * 1.8);
  const sway = Math.round(2 * cycle),
    bob = Math.round(cycle);
  const hair = side === 1 ? '#30223b' : '#392338',
    glint = side === 1 ? '#625372' : '#764647';
  function head(X, Y) {
    ctx.save();
    ctx.translate(X, Y);
    // Split ribbon tails, tied behind the ear.
    if (down) {
      polygon(cloth, -6, -3, -9, -6, -9, -15, -7, -19, -7, -9, -4, -3);
      rect(-8, -12, 1, 7, light);
    }
    for (const offset of down ? [] : [0, 5]) {
      const tip = offset ? 7 + sway : 1 - sway;
      polygon(ink, -4, -3, -11, -3 + offset, -20, tip - 1, -23 + offset, tip + 4, -13, tip + 2, -6, 1);
      polygon(cloth, -5, -2, -12, -2 + offset, -19, tip, -21 + offset, tip + 3, -13, tip + 1, -6, 0);
      line(-12, -2 + offset, -19 + offset, tip, 1, light);
    }
    if (women && !down) {
      polygon(ink, -4, -7, -10, -9, -14, -6, -15, 2, -19, 7, -12, 6, -9, 1, -8, -4, -4, -3);
      polygon(hair, -7, -6, -11, -7, -13, -4, -14, 3, -17, 5, -12, 4, -10, -4);
      rect(-13, -4, 2, 5, glint);
    }
    polygon(ink, -7, -5, 5, -6, 7, -2, 7, 1, 9, 4, 7, 5, 6, 9, 1, 9, -4, 6, -7, 1);
    polygon(shade, -5, -3, 6, -2, 6, 2, 8, 4, 6, 4, 5, 8, 1, 8, -4, 4);
    polygon(lit, -1, -1, 6, -1, 6, 3, 7, 4, 5, 4, 5, 7, 2, 7, 0, 5);
    rect(0, 4, 3, 1, skin);
    rect(3, 6, 3, 1, shadow);
    rect(1, 1, 4, 1, ink);
    rect(0, 0, 2, 1, ink);
    rect(2, 2, 3, 1, '#fffbe4');
    rect(4, 2, 1, 1, ink);
    rect(-5, 0, 3, 4, skin);
    rect(-4, 1, 1, 2, shade);
    if (side === 1) {
      polygon(
        ink,
        -6,
        2,
        -10,
        -2,
        -8,
        -2,
        -10,
        -7,
        -6,
        -6,
        -5,
        -10,
        -2,
        -8,
        2,
        -11,
        2,
        -9,
        7,
        -10,
        6,
        -7,
        10,
        -7,
        6,
        -2,
        -2,
        0,
      );
      polygon(hair, -6, -1, -8, -5, -4, -4, -4, -8, -2, -6, 1, -9, 1, -7, 5, -8, 4, -5, 8, -6, 4, -2);
      rect(-4, -6, 4, 1, glint);
      rect(1, -6, 3, 1, glint);
    } else {
      block(-8, -9, 15, 10, ink, 3);
      block(-7, -8, 13, 6, hair, 2);
      for (let i = 0; i < 4; i++) {
        block(-6 + i * 3, -9 + (i % 2), 4, 4, ink);
        rect(-5 + i * 3, -8 + (i % 2), 2, 1, glint);
      }
      rect(-6, -2, 3, 3, ink);
    }
    polygon(ink, -8, -4, 7, -4, 8, 0, -8, 1);
    polygon(cloth, -7, -3, 6, -3, 7, -1, -7, 0);
    rect(-1, -3, 7, 1, edge);
    rect(-8, -3, 3, 3, light);
    rect(-7, -1, 3, 1, fold);
    ctx.restore();
  }
  function fist(X, Y) {
    block(X - 4, Y - 4, 9, 9, ink, 2);
    block(X - 3, Y - 3, 7, 7, shade, 1);
    block(X - 3, Y - 3, 7, 5, lit);
    rect(X - 2, Y - 3, 5, 1, shine);
    rect(X - 1, Y - 2, 1, 2, skin);
    rect(X + 1, Y - 2, 1, 2, skin);
    rect(X, Y + 1, 4, 2, shadow);
    rect(X - 1, Y, 3, 2, skin);
    rect(X - 1, Y, 2, 1, lit);
  }
  function arm(a, b, c, d, e, f, near) {
    const n = women ? 6 : 8;
    for (const [w, col] of [
      [n + 2, ink],
      [n, near ? shade : shadow],
      [n - 2, near ? skin : shade],
    ]) {
      line(a, b, c, d, w, col);
      line(c, d, e, f, w, col);
    }
    block(a - 3, b - 4, 7, 7, near ? lit : skin, 2);
    line(c, d - 1, e, f - 1, n - 4, near ? lit : skin);
    rect(a - 1, b - 4, 3, 1, shine);
    rect(c - 2, d + 1, 3, 1, shade);
    fist(e, f);
  }
  function foot(X, Y, dir) {
    ctx.save();
    ctx.translate(X, Y);
    ctx.scale(dir, 1);
    polygon(ink, -4, -7, 3, -7, 4, -4, 9, -2, 9, 1, -4, 1);
    polygon(skin, -3, -6, 2, -6, 3, -3, 8, -1, 8, 0, -3, 0);
    rect(-3, -2, 5, 2, shade);
    rect(2, -2, 4, 1, lit);
    ctx.restore();
  }
  ctx.save();
  ctx.translate(Math.round(x), Math.round(y));
  ctx.scale(side === 1 ? 1 : -1, 1);
  if (down) {
    foot(21, -1, 1);
    line(-4, -7, 21, -5, 11, ink);
    line(-4, -7, 21, -5, 8, fold);
    polygon(ink, -3, -11, 9, -19, 15, -17, 23, -6, 18, -2, 11, -9, 4, -3, -4, -1);
    polygon(cloth, -1, -11, 9, -17, 14, -16, 21, -6, 18, -4, 11, -11, 4, -5, -3, -3);
    line(1, -10, 10, -16, 2, light);
    block(-23, -14, 23, 15, ink, 4);
    block(-22, -13, 20, 12, skin, 3);
    if (women) rect(-20, -13, 9, 12, cloth);
    ctx.save();
    ctx.translate(-25, -8);
    ctx.rotate(-Math.PI / 2);
    head(0, 0);
    ctx.restore();
    arm(-17, -8, -11, -5, -4, -4, true);
    ctx.restore();
    return;
  }
  if (angle) ctx.rotate(angle);
  if (kick) {
    foot(29, -31, 1);
    line(1, -25, 27, -34, 13, ink);
    line(1, -25, 27, -34, 10, fold);
    line(2, -27, 27, -36, 5, cloth);
    line(2, -29, 26, -38, 2, light);
  } else {
    foot(16, 0, 1);
    polygon(ink, -6, -26, 7, -26, 20, -19, 22, -14, 20, -5, 10, -4, 9, -12, -4, -14);
    polygon(fold, -4, -25, 7, -25, 19, -18, 20, -14, 19, -6, 11, -6, 10, -13, -4, -16);
    polygon(cloth, 1, -23, 7, -24, 18, -18, 19, -14, 14, -15, 17, -11, 11, -14, 7, -19);
    polygon(light, 6, -23, 16, -19, 18, -16, 13, -18);
    rect(12, -8, 7, 2, deep);
    rect(17, -13, 2, 4, cloth);
  }
  foot(-17, 0, -1);
  polygon(ink, -10, -27, 6, -26, 5, -19, -5, -13, -10, -4, -23, -4, -21, -11, -20, -15, -15, -17);
  polygon(cloth, -9, -26, 4, -25, 3, -20, -6, -14, -11, -5, -21, -6, -20, -14, -14, -16);
  polygon(fold, -17, -7, -11, -12, -16, -11, -6, -17, -2, -24, 4, -23, 2, -19, -6, -13, -11, -6);
  polygon(light, -19, -12, -13, -16, -10, -23, -5, -24, -10, -16);
  polygon(light, -20, -8, -15, -10, -18, -7);
  rect(-21, -7, 11, 2, deep);
  rect(-19, -7, 6, 1, light);
  ctx.translate(hit ? 2 : 0, bob);
  arm(
    6,
    -38,
    up ? 15 : hit ? 18 : grab ? 20 : 14,
    up ? -48 : hit ? -40 : grab ? -34 : -29,
    up ? 17 : hit ? 33 : grab ? 24 : 19,
    up ? -59 : hit ? -43 : grab ? -40 : -41 - sway,
    false,
  );
  polygon(
    ink,
    -12,
    -38,
    -8,
    -42,
    -3,
    -44,
    -3,
    -48,
    6,
    -48,
    6,
    -43,
    11,
    -40,
    12,
    -35,
    8,
    -28,
    8,
    -22,
    -10,
    -23,
    -9,
    -30,
  );
  polygon(
    shade,
    -11,
    -37,
    -7,
    -41,
    -2,
    -43,
    -2,
    -47,
    5,
    -47,
    4,
    -42,
    10,
    -39,
    11,
    -35,
    7,
    -28,
    7,
    -23,
    -9,
    -24,
    -7,
    -31,
  );
  polygon(skin, -7, -40, -3, -42, 3, -39, 5, -41, 10, -38, 9, -34, 6, -29, 6, -24, -3, -24, -6, -33);
  polygon(lit, -7, -39, -3, -41, 3, -38, 3, -35, 0, -34, -6, -35);
  polygon(lit, 4, -38, 6, -40, 9, -38, 10, -35, 5, -35);
  rect(-2, -34, 5, 1, shade);
  for (const y0 of [-32, -29, -26]) {
    rect(0, y0, 3, 2, lit);
    rect(4, y0, 2, 2, lit);
  }
  if (women) {
    polygon(ink, -10, -39, -6, -42, -2, -37, 6, -37, 6, -41, 9, -40, 12, -34, 9, -29, -8, -30);
    polygon(cloth, -9, -39, -6, -41, -3, -36, 7, -36, 7, -40, 8, -39, 11, -34, 8, -31, -7, -32);
    rect(-5, -37, 15, 6, cloth);
    rect(-6, -32, 15, 2, deep);
    rect(4, -32, 4, 1, edge);
    rect(0, -35, 9, 1, light);
  }
  rect(-10, -26 - bob, 18, 4, ink);
  rect(-9, -25 - bob, 16, 1, edge);
  rect(-9, -24 - bob, 16, 1, deep);
  head(up ? 0 : 3, -51);
  arm(
    -8,
    -38,
    up ? -17 : grab ? 1 : women ? -9 : -5,
    up ? -48 : grab ? -31 : -28,
    up ? -18 : grab ? 13 : women ? 0 : 5,
    up ? -58 : grab ? -34 : (women ? -40 : -38) + bob,
    true,
  );
  ctx.restore();
}
