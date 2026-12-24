'use strict';
// The wordmark is built on an 11-row tile grid. Horizontal bands form the bevel.
function wordmark() {
  const c = document.querySelector('#logo'),
    p = c.getContext('2d');
  const letters = {
    F: [
      '11111111',
      '11111111',
      '11111111',
      '11100000',
      '11111110',
      '11111110',
      '11111110',
      '11100000',
      '11100000',
      '11100000',
      '11100000',
    ],
    O: [
      '011111110',
      '111111111',
      '111111111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111111111',
      '111111111',
      '011111110',
    ],
    U: [
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111111111',
      '111111111',
      '011111110',
    ],
    R: [
      '111111110',
      '111111111',
      '111111111',
      '111000111',
      '111000111',
      '111111110',
      '111111100',
      '111011110',
      '111001111',
      '111000111',
      '111000111',
    ],
    T: [
      '111111111',
      '111111111',
      '111111111',
      '000111000',
      '000111000',
      '000111000',
      '000111000',
      '000111000',
      '000111000',
      '000111000',
      '000111000',
    ],
    H: [
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111111111',
      '111111111',
      '111111111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
    ],
    J: [
      '001111111',
      '001111111',
      '001111111',
      '000000111',
      '000000111',
      '000000111',
      '111000111',
      '111000111',
      '111111111',
      '111111111',
      '011111110',
    ],
    D: [
      '111111100',
      '111111110',
      '111111111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111000111',
      '111111111',
      '111111110',
      '111111100',
    ],
    G: [
      '011111110',
      '111111111',
      '111111111',
      '111000000',
      '111000000',
      '111011111',
      '111011111',
      '111000111',
      '111111111',
      '111111111',
      '011111110',
    ],
    E: [
      '11111111',
      '11111111',
      '11111111',
      '11100000',
      '11111110',
      '11111110',
      '11111110',
      '11100000',
      '11111111',
      '11111111',
      '11111111',
    ],
  };
  let x = 1,
    blocks = [];
  for (const a of 'FOURTH JUDGE') {
    if (a === ' ') {
      x += 4;
      continue;
    }
    letters[a].forEach((row, y) =>
      [...row].forEach((bit, i) => {
        if (bit === '1') blocks.push([x + i, y + 1]);
      }),
    );
    x += letters[a][0].length + 1;
  }
  c.width = x + 1;
  c.height = 16;
  for (const [dy, color] of [
    [3, '#080516'],
    [2, '#423566'],
    [1, '#847ca8'],
    [0, '#fff'],
  ]) {
    if (dy === 3 || dy === 0) {
      p.fillStyle = '#09071a';
      for (const [i, j] of blocks) p.fillRect(i - 1, j + dy - 1, 3, 3);
    }
    if (dy === 0)
      for (let k = 2; k > 0; k--) {
        p.fillStyle = k === 2 ? '#534675' : '#9c95be';
        for (const [i, j] of blocks) p.fillRect(i, j + k, 1, 1);
      }
    p.fillStyle = color;
    for (const [i, j] of blocks) {
      if (!dy) p.fillStyle = j >= 10 ? '#e4e3f4' : '#fff';
      p.fillRect(i, j + dy, 1, 1);
    }
  }
}
wordmark();
// Original 52x56 characters. Separate limbs, glove and headband frames.
function drawFighter(canvas, blue, frame = 0) {
  const ctx = canvas.getContext('2d'),
    k = '#100d23',
    hair = blue ? '#311d32' : '#24192a',
    h = blue ? '#71384c' : '#52334b',
    skin = blue ? '#da8450' : '#ffb578',
    lit = blue ? '#fca85f' : '#ffda98',
    shade = blue ? '#a94c42' : '#dc7256',
    dark = blue ? '#103397' : '#a00d37',
    base = blue ? '#166aff' : '#f32347',
    light = blue ? '#75cfff' : '#ff9791',
    white = '#fff5e6';
  ctx.clearRect(0, 0, 52, 56);
  const rect = (x, y, w, t, c) => {
    ctx.fillStyle = c;
    ctx.fillRect(x, y, w, t);
  };
  const box = (x, y, w, t, c, r = 1) => {
    rect(x + r, y, w - 2 * r, t, c);
    rect(x, y + r, w, t - 2 * r, c);
  };
  const glove = (x, y) => {
    box(x, y, 12, 12, k, 2);
    box(x + 1, y + 1, 10, 9, dark, 2);
    box(x + 2, y + 1, 8, 7, base, 1);
    rect(x + 3, y + 2, 4, 1, light);
    rect(x + 2, y + 3, 1, 2, light);
    rect(x + 2, y + 9, 8, 2, k);
    rect(x + 3, y + 9, 6, 1, white);
    box(x + 8, y + 5, 4, 5, k);
    rect(x + 9, y + 6, 2, 3, base);
  };
  // Planted feet and wrapped ankles
  for (const [x, z] of [
    [10, 0],
    [30, 1],
  ]) {
    box(x, 42, 10, 12, k, 2);
    rect(x + 2, 44, 6, 7, skin);
    rect(x + 2, 44, 2, 6, shade);
    rect(x + 1, 48, 8, 3, white);
    rect(x + 1, 49, 8, 1, '#beb5d7');
    box(x - 1, 50, 14, 5, k);
    rect(x + 1, 51, 9, 2, skin);
    rect(x + 8, 52, 4, 1, lit);
  }
  ctx.save();
  ctx.translate(0, frame === 1 ? 1 : 0);
  // Rash guard and shorts
  box(15, 25, 21, 17, k, 4);
  box(16, 26, 19, 14, dark, 3);
  rect(20, 28, 12, 10, base);
  rect(25, 30, 7, 2, white);
  rect(25, 32, 3, 2, white);
  box(10, 37, 28, 10, k, 2);
  rect(13, 38, 22, 2, white);
  rect(13, 40, 22, 4, '#39304e');
  rect(24, 41, 2, 6, k);
  rect(13, 40, 3, 5, base);
  rect(32, 40, 3, 5, base);
  rect(11, 45, 12, 2, k);
  rect(27, 45, 11, 2, k);
  box(30, 29, 13, 8, k);
  rect(32, 30, 9, 5, skin);
  glove(36, 22 + (frame === 2 ? 1 : 0));
  // Bandana tails
  for (let i = 0; i < 13; i++) {
    let dy = Math.round(Math.sin(i * 0.36 + frame) * 1.5);
    rect(2 + i, 12 + dy, 2, 6, k);
    rect(2 + i, 13 + dy, 2, 3, base);
    if (i > 2) {
      rect(2 + i, 21 + dy - Math.floor(i / 3), 1, 5, k);
      rect(2 + i, 22 + dy - Math.floor(i / 3), 1, 3, dark);
    }
  }
  box(11, 3, 29, 26, k, 4);
  box(12, 4, 27, 23, hair, 4);
  box(16, 11, 23, 17, k, 3);
  box(18, 12, 20, 15, shade, 3);
  box(20, 13, 18, 12, skin, 2);
  rect(24, 25, 11, 1, skin);
  box(13, 17, 6, 7, k);
  box(14, 18, 4, 5, skin);
  rect(16, 19, 2, 2, shade);
  // Spiky hair
  for (const [x, y] of [
    [11, 5],
    [15, 2],
    [20, 0],
    [25, 2],
    [29, 1],
    [34, 3],
  ]) {
    rect(x, y, 5, 6, k);
    rect(x + 1, y + 1, 4, 7, hair);
    rect(x + 1, y + 2, 2, 2, h);
  }
  rect(13, 9, 23, 3, hair);
  rect(17, 6, 5, 1, h);
  rect(29, 5, 5, 1, h);
  box(10, 10, 31, 7, k);
  rect(11, 11, 29, 4, base);
  rect(12, 12, 21, 1, light);
  rect(11, 14, 13, 1, dark);
  rect(17, 16, 3, 4, hair);
  rect(20, 16, 2, 2, hair);
  rect(24, 18, 3, 4, k);
  rect(35, 18, 2, 4, k);
  rect(24, 18, 1, 1, white);
  rect(22, 16, 3, 1, k);
  rect(25, 17, 3, 1, k);
  rect(36, 16, 2, 1, k);
  rect(22, 22, 3, 1, shade);
  rect(30, 23, 3, 1, k);
  rect(31, 21, 2, 1, lit);
  box(10, 29, 14, 10, k, 2);
  box(12, 30, 11, 7, skin, 2);
  rect(13, 35, 7, 2, shade);
  glove(15, 24 + (frame === 2 ? -1 : 0));
  ctx.restore();
}
let tic = 0;
function renderActors() {
  document
    .querySelectorAll('.actor canvas')
    .forEach((c, i) => drawFighter(c, i, [0, 1, 0, 2][(tic + i * 2) % 4]));
}
renderActors();
if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
  setInterval(() => {
    if (
      !document.hidden &&
      !document.querySelector('#stage').hidden &&
      !document.querySelector('dialog').open
    ) {
      tic++;
      renderActors();
    }
  }, 255);
