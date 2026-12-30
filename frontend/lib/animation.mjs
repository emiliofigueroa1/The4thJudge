import { duration, replayFrame } from './choreography.mjs';
import { drawReferee } from './referee.mjs';
import { drawFighter } from './fighters.mjs';
export { duration };

export function family(kind, technique = '') {
  if (kind === 'decision') return 'decision';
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
const ink = '#110e24',
  white = '#fff4dd';
export function paint(ctx, t, style, winner, women, reduced = false) {
  ctx.imageSmoothingEnabled = false;
  // Extra backing pixels let a sprite travel smoothly between grid points.
  const W = 184,
    H = 88;
  ctx.save();
  ctx.scale(ctx.canvas.width / W, ctx.canvas.height / H);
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
  function spark(x, y, n, c) {
    r(x - n, y - 1, 2 * n + 1, 3, c);
    r(x - 1, y - n, 3, 2 * n + 1, c);
    if (n > 4) b(x - 3, y - 3, 7, 7, c, 2);
  }
  const mid = W / 2,
    floor = H - 9,
    sign = winner === 2 ? -1 : 1;
  const scene = replayFrame(t, style, winner, reduced);
  const dust = (x, y, scale) => {
    for (let i = 0; i < 17; i++) {
      const a = i * 2.4 + t * 0.006,
        rad = 8 + (i % 4) * 3,
        s = scale * (10 + (i % 5));
      const X = x + Math.cos(a) * rad * scale,
        Y = y + Math.sin(a) * rad * scale * 0.76;
      b(X - s, Y - s, s * 2 + 2, s * 2 + 2, ink, Math.floor(s / 2));
      b(X - s + 1, Y - s + 1, s * 2, s * 2, ['#b0b2c6', '#777e9a', '#dbdfea'][i % 3], Math.floor(s / 2));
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
  function put(side, pose) {
    const x = mid + sign * pose.x;
    b(x - 15, floor - 2, 31, 6, '#10072b88', 2);
    drawFighter(ctx, side, x, floor - pose.lift, pose, women, t, reduced, r, b, line);
  }
  const leadSide = winner === 2 ? 2 : 1;
  const { lead, rival, impact } = scene;
  // The attacker is in front for the contact frame. Keep the tapping hand visible.
  if (rival.cross || rival.jab) {
    put(leadSide, lead);
    put(3 - leadSide, rival);
  } else {
    put(3 - leadSide, rival);
    put(leadSide, lead);
  }
  if (scene.referee) {
    drawReferee(ctx, mid, floor, scene, sign, r, b, line);
  }
  if (impact) {
    const x = mid + sign * impact.x,
      y = floor - impact.height;
    const radius = Math.round(7 * Math.sin(Math.PI * impact.progress));
    spark(x, y, radius, '#ffbe25');
    spark(x, y, Math.ceil(radius / 2), white);
    for (const dx of [-1, 1])
      for (const dy of [-1, 1]) {
        const offset = 3 + impact.progress * 8;
        r(x + dx * offset, y + dy * offset, 2, 2, '#ffdc47');
      }
  }
  if (scene.dust > 0.16) {
    dust(mid + (sign * (lead.x + rival.x)) / 2, floor - 27, scene.dust);
  }
  if (scene.stop) {
    const size = 11 * scene.stop;
    b(mid - size, floor - 42 - size, 2 * size + 1, 2 * size + 1, white, Math.floor(size / 3));
    r(mid - size * 0.3, floor - 42 - size * 0.8, size * 0.6, size * 1.6, '#dd2243');
    r(mid - size * 0.8, floor - 42 - size * 0.3, size * 1.6, size * 0.6, '#dd2243');
  }
  if (scene.tap) {
    ctx.fillStyle = '#ffed82';
    ctx.font = 'bold 10px monospace';
    ctx.textAlign = 'center';
    ctx.globalAlpha = scene.tap;
    ctx.fillText('TAP!', mid + sign * 28, floor - 52 - 3 * scene.tap);
  }
  if (style !== 'decision' && winner && t >= duration) {
    for (let i = 0; i < 8; i++) {
      spark(
        mid + sign * (lead.x + (i % 2 ? 1 : -1) * (18 + i)),
        floor - 32 - (i % 4) * 9 - lead.lift / 2,
        2,
        i % 2 ? '#ffcd4f' : white,
      );
    }
  }
  ctx.restore();
}
