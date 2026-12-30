// Stage coordinates are in original sprite pixels. The leading character starts
// on the left. The painter mirrors the whole scene for a blue-corner win.
export const duration = 2180;
export const decisionCue = 1540;
export const durationFor = (style) => (style === 'decision' ? 2780 : duration);
const spread = 55.5;
const clamp = (x) => Math.max(0, Math.min(x, 1));
function ease(x) {
  const t = clamp(x);
  return t * t * (3 - 2 * t);
}
const arc = (t) => 4 * t * (1 - t);
const holds = ['hold', 'back', 'lock', 'triangle'];
const opening = [
  [320, 'lead', 'jab'],
  [535, 'rival', 'cross'],
];
const exchange = [...opening, [765, 'lead', 'cross'], [987, 'rival', 'jab']];

function guard(x) {
  return {
    x,
    lift: 0,
    stride: 0,
    lean: 0,
    jab: 0,
    cross: 0,
    kick: 0,
    elbow: 0,
    grab: 0,
    wrap: 0,
    turn: 0,
    kneel: 0,
    fall: 0,
    tap: 0,
    cheer: 0,
    lineup: 0,
    raise: 0,
  };
}

// This arm faces the center of the cage. Both sprites use the same wrist
// coordinate so the black glove follows the fighter through the whole arc.
export function insideArm(raise) {
  const swing = Math.sin(Math.PI * raise);
  const elbowX = 14 + 7 * raise + 6 * swing;
  const elbowY = -29 - 21 * raise + 3 * swing;
  const fistX = 21 + 9 * swing;
  const fistY = -20 - 46 * raise;
  return {
    elbowX,
    elbowY,
    fistX,
    fistY,
    wristX: fistX + 0.4 * (elbowX - fistX),
    wristY: fistY + 0.4 * (elbowY - fistY),
  };
}

function decisionEnding(scene, t, winner, ramp) {
  const separate = ramp(1430, 1860);
  const lineup = ramp(decisionCue, 1940);
  for (const [fighter, dir] of [
    [scene.lead, -1],
    [scene.rival, 1],
  ]) {
    fighter.x += dir * 23 * separate;
    fighter.stride = dir * Math.sin(2 * Math.PI * separate);
    fighter.lift = 2 * arc(separate);
    fighter.lineup = lineup;
  }
  const entrance = ramp(1660, 2140);
  if (entrance > 0) {
    scene.referee = { entrance, reach: ramp(2020, 2240) };
  }
  if (winner === 1 || winner === 2) scene.lead.raise = ramp(2320, durationFor('decision'));
}

// Compute poses from elapsed time, never by counting frames. A slow frame
// cannot lengthen a fight, double a hit, or change the result.
export function replayFrame(t, style, winner, reduced = false) {
  const lead = guard(-spread),
    rival = guard(spread);
  const scene = { lead, rival, dust: 0, tap: 0, stop: 0, impact: null };
  if (t < 0) return scene;
  const decision = style === 'decision';
  if (!decision && t >= duration) {
    if (winner) {
      lead.x += 7;
      lead.cheer = 1;
      lead.lift = reduced ? 0 : 12 * arc(((t - duration) % 670) / 670);
      rival.x -= 16;
      rival.fall = 1;
    }
    return scene;
  }
  const ramp = (from, to) => ease((t - from) / (to - from));
  const pulse = (from, at, to) => ramp(from, at) - ramp(at, to);
  const hold = holds.includes(style);
  const stoppage = style === 'stoppage';
  const scramble = style === 'scramble';
  const close = ramp(0, 300);
  for (const [side, dir] of [
    [lead, -1],
    [rival, 1],
  ]) {
    side.x = dir * (spread - (spread - 24) * close);
    side.stride = Math.sin(4 * Math.PI * close) * dir;
    side.lift = 2.2 * Math.abs(side.stride);
    side.lean = 0.23 * arc(close);
  }

  function strike(at, source, move) {
    const dir = source === 'lead' ? 1 : -1;
    const striker = scene[source];
    const target = dir === 1 ? rival : lead;
    const reach = pulse(at - 113, at, at + 143);
    const recoil = pulse(at - 4, at + 61, at + 179);
    const load = pulse(at - 175, at - 98, at - 18);
    striker[move] = reach;
    striker.x += dir * ((move === 'elbow' ? 11 : 5) * reach - 2 * load);
    striker.lean += (move === 'kick' ? -0.17 : 0.19) * reach - 0.08 * load;
    target.lean -= 0.24 * recoil;
    target.x += dir * 3 * recoil;
    if (t >= at - 8 && t < at + 98) {
      scene.impact = { x: dir * 15, height: move === 'kick' ? 41 : 48, progress: (t - at + 8) / 106 };
    }
  }
  for (const args of hold || stoppage ? opening : exchange) strike(...args);

  if (hold) {
    // Change levels together, settle, tap twice, then release before standing.
    const entry = ramp(655, 1090);
    const release = ramp(1570, 1840);
    const clinch = entry - release;
    const seated = style === 'back';
    const angle = { back: 0.1, lock: 0.68, triangle: 0.52, hold: 0.84 }[style];
    lead.x += (seated ? 9 : 24) * clinch;
    lead.lean += angle * clinch;
    lead.kneel = clinch;
    lead.grab = ramp(635, 955) - ramp(1540, 1720);
    rival.x -= (seated ? 17 : 6) * entry;
    if (seated) {
      // Turn under the arm before settling into the seated back hold.
      rival.turn = ramp(730, 845) - ramp(1570, 1690);
      lead.wrap = ramp(825, 1090) - ramp(1520, 1650);
    }
    rival.lean -= (seated ? 0.12 : 0.08) * clinch;
    rival.kneel = seated ? entry - ramp(1590, 1790) : 0;
    rival.fall = seated ? ramp(1610, 1830) : ramp(770, 1140);
    rival.tap = pulse(1170, 1250, 1340) + pulse(1350, 1430, 1520);
    scene.tap = ramp(1180, 1250) - ramp(1510, 1620);
  } else if (stoppage) {
    const separate = ramp(650, 960);
    lead.x -= 10 * separate;
    rival.x += 10 * separate;
    scene.stop = ramp(830, 960) - ramp(1450, 1580);
    rival.fall = ramp(1480, 1810);
  } else if (scramble || decision) {
    // Keep the original cartoon scramble short so both counters stay visible.
    const clinch = pulse(1070, 1250, 1530);
    const drift = 4 * Math.sin(t / 49) * clinch;
    lead.x += 12 * clinch + drift;
    rival.x -= 12 * clinch - drift;
    lead.jab += clinch;
    rival.cross += clinch;
    scene.dust = (ramp(1080, 1230) - ramp(1380, 1550)) * (0.92 + 0.08 * Math.sin(t / 23));
    if (decision) {
      decisionEnding(scene, t, winner, ramp);
      return scene;
    }
    if (winner) rival.fall = ramp(1430, 1780);
  } else {
    strike(1300, 'lead', style === 'strike' ? 'cross' : style);
    rival.fall = ramp(1340, 1660);
    rival.lean -= 0.19 * pulse(1360, 1450, 1590);
    lead.x += 2 * pulse(1140, 1300, 1510);
  }
  // Keep a draw neutral. Land in exactly the same positions as the result loop.
  const exit = ramp(hold ? 1660 : 1450, duration);
  const settle = ramp(hold ? 1580 : 1420, hold ? 1950 : 1830);
  lead.x += (-spread + (winner ? 7 : 0) + 24) * exit;
  rival.x += (spread - (winner ? 16 : 0) - 24) * settle;
  if (hold) rival.x += (style === 'back' ? 17 : 6) * settle;
  if (stoppage) {
    lead.x += 10 * exit;
    rival.x -= 10 * settle;
  }
  lead.lift += 4 * arc(exit);
  lead.cheer = winner ? ramp(1840, duration) : 0;
  return scene;
}
