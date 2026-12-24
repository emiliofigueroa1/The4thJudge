// All actors are original nonhuman corner mascots. The match data supplies only
// the corner, broad outcome, kit, and animation family. No athlete likenesses.
export function family(kind, technique = '') {
  if (kind === 'decision') return 'scramble';
  if (kind === 'knockout') {
    if (/doctor|stoppage|injur|retir|exhaust|\bcut\b/i.test(technique)) return 'stoppage';
    if (/kick|knee/i.test(technique)) return 'kick';
    if (/elbow/i.test(technique)) return 'elbow';
    return 'strike';
  }
  if (/arm triangle/i.test(technique)) return 'hold';
  if (/triangle/i.test(technique)) return 'triangle';
  if (/rear naked|rear choke/i.test(technique)) return 'back';
  if (/armbar|kimura|heel|lock/i.test(technique)) return 'lock';
  return 'hold';
}
export const duration = 2950;
const clamp = (x) => Math.max(0, Math.min(x, 1)),
  ease = (x) => x * x * (3 - 2 * x);
const ink = '#110e24',
  white = '#fff4dd',
  cream = '#ffc682';
export function paint(ctx, t, style, winner, women, reduced = false) {
  ctx.imageSmoothingEnabled = false;
  const W = ctx.canvas.width,
    H = ctx.canvas.height;
  ctx.clearRect(0, 0, W, H);
  function r(x, y, w, h, c) {
    ctx.fillStyle = c;
    ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  }
  function b(x, y, w, h, c, k = 1) {
    r(x + k, y, w - k * 2, h, c);
    r(x, y + k, w, h - k * 2, c);
  }
  function line(x1, y1, x2, y2, n, c) {
    const N = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1)));
    for (let i = 0; i <= N; i++)
      r(x1 + ((x2 - x1) * i) / N - n / 2, y1 + ((y2 - y1) * i) / N - n / 2, n, n, c);
  }
  function limb(x, y, X, Y, c, n = 6) {
    line(x, y, X, Y, n, ink);
    line(x, y, X, Y, n - 2, c);
  }
  function spark(x, y, n, c) {
    r(x - n, y - 1, 2 * n + 1, 3, c);
    r(x - 1, y - n, 3, 2 * n + 1, c);
    if (n > 4) b(x - 3, y - 3, 7, 7, c, 2);
  }
  function actor(side, x, y, pose, angle = 0) {
    const fox = side === 1,
      fur = fox ? '#ff9849' : '#91afe2',
      shade = fox ? '#c84a32' : '#536492',
      hi = fox ? cream : '#d7ebff',
      band = fox ? '#ff223e' : '#178aff',
      dark = fox ? '#aa1335' : '#1543b2',
      light = fox ? '#ff8f81' : '#68e7ff';
    ctx.save();
    ctx.translate(Math.round(x), Math.round(y));
    ctx.scale(fox ? 1 : -1, 1);
    if (pose === 'down') {
      ctx.translate(12, -12);
      ctx.rotate(-Math.PI / 2);
      ctx.translate(0, 12);
    } else if (angle) ctx.rotate(angle);
    const cheering = pose === 'cheer',
      grab = pose === 'grab',
      attack = pose === 'hit',
      kick = pose === 'kick';
    // White-tipped tails, wrapped ankles, shorts or leggings.
    const sway = reduced || pose === 'down' ? 0 : Math.round(Math.sin(t * 0.009 + side) * 2);
    if (pose !== 'down') {
      limb(-5, -11, -17, -14, shade, 8);
      limb(-17, -14, -21, -20 + sway, fur, 8);
      limb(-21, -20 + sway, -23, -24 + sway, white, 7);
    }
    for (const j of [-1, 1]) {
      const X = j === 1 && kick ? 24 : j * 8,
        Y = j === 1 && kick ? -23 : -3;
      limb(j * 4, -13, X, Y, women ? dark : fur, 7);
      b(X - 3, Y - 2, 9, 6, ink);
      r(X - 2, Y, 6, 2, hi);
      r(X - 2, Y - 2, 4, 2, band);
    }
    b(-8, -27, 17, 16, ink, 3);
    b(-7, -26, 15, 14, fur, 2);
    b(-3, -25, 8, 12, hi, 2);
    if (women) {
      r(-6, -25, 13, 6, band);
      r(-6, -21, 13, 2, dark);
      r(1, -23, 3, 1, white);
    }
    b(-10, -15, 20, 9, ink, 2);
    r(-8, -14, 16, 2, white);
    r(-8, -12, 16, 4, '#35304c');
    r(-8, -12, 3, 4, band);
    r(6, -12, 2, 4, band);
    r(-1, -10, 2, 4, ink);
    // Tall ears and a bandana, drawn on a square pixel grid.
    ctx.save();
    ctx.translate(0, pose === 'idle' && !reduced ? Math.floor(Math.sin(t * 0.012 + side)) : 0);
    for (const j of [-1, 1]) {
      const ex = j * 10;
      for (let i = 0; i < 10; i++) {
        const w = 1 + Math.floor(i * 0.54);
        r(ex - w, -51 + i, 2 * w + 1, 1, ink);
        if (i > 1) r(ex - w + 2, -51 + i, 2 * w - 3, 1, i < 5 ? fur : shade);
      }
    }
    if (women) {
      b(-20, -40, 10, 12, ink, 2);
      b(-19, -39, 8, 10, shade, 2);
      r(-18, -38, 5, 2, fur);
    }
    if (pose !== 'down')
      for (const dy of [-5, 2]) {
        limb(-12, -39, -20, -39 + dy + sway, band, 5);
        r(-22, -40 + dy + sway, 3, 2, light);
      }
    b(-14, -44, 29, 21, ink, 4);
    b(-13, -43, 27, 19, shade, 4);
    b(-10, -43, 23, 18, fur, 3);
    b(-15, -41, 31, 6, ink);
    r(-14, -40, 29, 4, band);
    r(-14, -40, 25, 1, light);
    r(-14, -37, 7, 1, dark);
    b(-2, -30, 16, 6, white, 2);
    r(6, -30, 4, 2, ink);
    r(-9, -32, 3, 2, hi);
    r(-7, -30, 3, 2, hi);
    r(-6, -28, 4, 2, white);
    for (const x of [-3, 10]) {
      if (pose === 'down') {
        line(x - 1, -33, x + 2, -30, 1, ink);
        line(x + 2, -33, x - 1, -30, 1, ink);
      } else if (cheering) {
        r(x - 1, -32, 4, 1, ink);
        r(x, -33, 2, 1, ink);
      } else {
        r(x, -34, 3, 4, ink);
        r(x, -34, 1, 1, white);
      }
    }
    r(7, -28, 1, 1, ink);
    r(6, -27, 3, 1, ink);
    if (cheering) r(6, -27, 3, 2, ink);
    ctx.restore();
    for (const j of [-1, 1]) {
      const ax = j * 7,
        px = cheering ? j * 16 : grab ? 15 + j * 3 : attack && j === 1 ? 26 : j === 1 ? 14 : -5;
      const py = cheering ? -37 : grab ? -24 + j * 4 : attack && j === 1 ? -28 : j === 1 ? -23 : -21;
      limb(ax, -22, px, py, shade, 7);
      b(px - 4, py - 4, 8, 8, ink, 2);
      b(px - 3, py - 3, 6, 5, fur);
      r(px - 2, py - 3, 4, 1, hi);
      r(px - 3, py + 1, 6, 2, white);
      r(px - 3, py + 2, 6, 1, band);
    }
    ctx.restore();
  }
  const mid = W / 2,
    floor = H - 9,
    spread = Math.min(W * 0.302, 56),
    sign = winner === 2 ? -1 : 1;
  const mirrored = winner === 2 ? 2 : 1,
    other = 3 - mirrored;
  const idle = t < 0,
    end = t >= duration,
    phase = Math.max(0, t);
  const ramp = (a, b) => clamp((phase - a) / (b - a));
  const hop = (f) => 4 * f * (1 - f);
  const dust = (x, y, scale) => {
    for (let i = 0; i < 17; i++) {
      const a = i * 2.4 + t * 0.006,
        rad = 8 + (i % 4) * 3,
        s = scale * (10 + (i % 5));
      const X = x + Math.cos(a) * rad * scale,
        Y = y + Math.sin(a) * rad * scale * 0.76;
      b(X - s, Y - s, s * 2 + 2, s * 2 + 2, ink, 5);
      b(X - s + 1, Y - s + 1, s * 2, s * 2, ['#b0b2c6', '#777e9a', '#dbdfea'][i % 3], 5);
      r(X - s * 0.45, Y - s + 2, Math.max(2, s * 0.6), 2, white);
    }
    for (let i = 0; i < 5; i++) {
      const a = i * 1.25 + t * 0.003;
      spark(
        x + Math.cos(a) * 38 * scale,
        y + Math.sin(a) * 26 * scale,
        3 + (i % 3),
        i % 2 ? white : '#ffdc47',
      );
    }
  };
  function put(s, X, jump, pose, angle) {
    const x = mid + sign * X;
    b(x - 15, floor - 2, 31, 6, '#10072b88', 2);
    actor(s, x, floor - jump, pose, angle);
  }
  const A = (...args) => put(mirrored, ...args),
    B = (...args) => put(other, ...args);
  if (idle) {
    A(-spread, 0, 'idle');
    B(spread, 0, 'idle');
    return;
  }
  if (end) {
    if (!winner) {
      A(-spread, 0, 'idle');
      B(spread, 0, 'idle');
      return;
    }
    const leap = reduced ? 0 : hop(((phase - duration) % 670) / 670);
    B(spread - 16, 0, 'down');
    A(-spread + 7, leap * 12, 'cheer');
    for (let i = 0; i < 8; i++)
      spark(
        mid + sign * (-spread + 7 + (i % 2 ? 1 : -1) * (18 + i)),
        floor - 32 - (i % 4) * 9 - leap * 6,
        2,
        i % 2 ? '#ffcd4f' : white,
      );
    return;
  }
  if (t < 720) {
    for (const [i, draw] of [A, B].entries()) {
      const f = ease(ramp(100 + i * 60, 705));
      draw((i ? 1 : -1) * (spread - (spread - 18) * f), hop(f) * 9, 'idle');
    }
    return;
  }
  if (style === 'stoppage' && t < 2350) {
    const step = ease(ramp(760, 1350)) * 13;
    A(-18 - step, 0, 'idle');
    B(18 + step, 0, 'idle');
    if (t > 910) {
      b(mid - 11, floor - 42, 23, 23, white, 4);
      r(mid - 3, floor - 39, 7, 17, '#dd2243');
      r(mid - 8, floor - 34, 17, 7, '#dd2243');
    }
    return;
  }
  if (style === 'scramble') {
    if (t < 2350) {
      const x = Math.round(Math.sin(t * 0.012) * 11);
      A(-11 + x, 0, 'hit');
      B(11 + x, 0, 'hit');
      dust(mid + x, floor - 25 + Math.sin(t * 0.02) * 4, 0.85 + 0.13 * Math.sin(t * 0.026));
      return;
    }
  } else if (['strike', 'elbow', 'kick', 'stoppage'].includes(style)) {
    if (t < 1770) {
      const f = ramp(1280, 1520),
        go = t >= 1240 && t <= 1600;
      A(
        -17 + f * 6,
        go && style === 'kick' ? 5 : 0,
        go ? (style === 'kick' ? 'kick' : style === 'elbow' ? 'grab' : 'hit') : 'idle',
      );
      B(17 + 7 * f, hop(f) * 6, 'idle', -0.23 * f);
      if (go) {
        spark(mid + sign * 9, floor - 28, 10, '#ffbe25');
        spark(mid + sign * 9, floor - 28, 6, white);
      }
      return;
    }
    if (t < 2350) {
      A(-13, 0, 'idle');
      B(spread - 16, 0, 'down');
      return;
    }
  } else if (t < 2350) {
    const f = ease(ramp(720, 1090)),
      x = Math.round(Math.sin(t * 0.035) * 1.5);
    if (style === 'back') {
      A(-18 + f * 14, 3, 'grab');
      B(18 - 8 * f + x, 0, 'idle', -0.2 * f);
    } else if (style === 'triangle' || style === 'lock') {
      A(-18 + f * 7, 0, style === 'triangle' ? 'kick' : 'grab', 1.0 * f);
      B(18 - 4 * f + x, 0, 'grab', 0.52 * f);
    } else {
      B(17 - 4 * f, 0, f > 0.6 ? 'down' : 'idle');
      A(-18 + f * 12, hop(f) * 11, 'grab', 0.73 * f);
    }
    if (t > 1600) {
      ctx.fillStyle = '#ffed82';
      ctx.font = 'bold 10px monospace';
      ctx.textAlign = 'center';
      ctx.fillText('TAP!', mid + sign * 28, floor - 53);
    }
    return;
  }
  const out = ease(ramp(2350, duration));
  A(-12 - (spread - 19) * out, 7 * hop(out), 'idle');
  B(
    16 + (spread - 32) * out,
    winner ? 10 * hop(out) : 0,
    winner && out > 0.5 ? 'down' : 'idle',
    winner ? -1.15 * out : 0,
  );
}
