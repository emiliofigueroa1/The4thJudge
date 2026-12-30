// Presentation calculations only. The published engine owns all scores and outcomes.
export const factors = {
  significant_landed: 'Significant strikes',
  other_landed: 'Other strikes',
  knockdowns: 'Knockdowns',
  takedowns_landed: 'Takedowns',
  control_seconds: 'Control time',
  reversals: 'Reversals',
};
export const targets = { head: 'Head', body: 'Body', leg: 'Legs' };
export const positions = { distance: 'Distance', clinch: 'Clinch', ground: 'Ground' };
export const measures = {
  total: 'Total strikes',
  significant: 'Significant strikes',
  ...targets,
  ...positions,
  takedowns: 'Takedowns',
};
const columns = [
  'submission_attempts',
  'knockdowns',
  'control_seconds',
  'reversals',
  ...Object.keys(measures).flatMap((x) => [x + '_landed', x + '_attempted']),
];
export function clock(s) {
  return Number.isInteger(s) && s >= 0
    ? Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0')
    : '—';
}
export function accuracy(landed, attempted) {
  return Number.isFinite(landed) &&
    Number.isFinite(attempted) &&
    landed >= 0 &&
    landed <= attempted &&
    attempted > 0
    ? Math.round((100 * landed) / attempted) + '%'
    : '—';
}
export function values(f, n = 0) {
  return [1, 2].map((side) => {
    const rows = f.rounds.filter((row) => row.side === side && (!n || row.round_no === n));
    const complete =
      rows.every((r) => Number.isInteger(r.round_no) && r.round_no >= 1 && r.round_no <= f.end_round) &&
      rows.length === (n ? 1 : f.end_round) &&
      new Set(rows.map((r) => r.round_no)).size === rows.length;
    const data = {};
    for (const key of columns) {
      data[key] =
        complete && rows.every((r) => Number.isFinite(r[key]))
          ? rows.reduce((sum, r) => sum + r[key], 0)
          : null;
    }
    data.other_landed =
      data.total_landed != null &&
      data.significant_landed != null &&
      data.total_landed >= data.significant_landed
        ? data.total_landed - data.significant_landed
        : null;
    if (n && complete) data.earned = rows[0].earned;
    return data;
  });
}
export function scores(f, n) {
  return [1, 2].map((side) => f.scores?.find((s) => s.side === side && s.round_no === n)?.score ?? null);
}
export function biggestGap(pair) {
  const gaps = Object.keys(factors).map((key) => {
    const [a, b] = pair.map((row) => row.earned?.[key]);
    if (!Number.isFinite(a) || !Number.isFinite(b) || a === b) return null;
    return { label: factors[key], side: a > b ? 1 : 2, gap: Math.abs(a - b) };
  });
  return gaps.filter(Boolean).sort((a, b) => b.gap - a.gap)[0];
}

// Use the same scale and the same missing-data rules for both corners and every round.
export function strikeRounds(fight) {
  const rounds = Array.from({ length: fight.end_round }, (_, i) =>
    values(fight, i + 1).map((side) => side.significant_landed),
  );
  const peak = Math.max(0, ...rounds.flat().filter(Number.isFinite));
  return rounds.map((pair) =>
    pair.map((count) => ({
      count,
      percent: peak && count != null ? (100 * count) / peak : 0,
    })),
  );
}
