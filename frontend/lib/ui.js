export const divisions = [
  'Flyweight',
  'Bantamweight',
  'Featherweight',
  'Lightweight',
  'Welterweight',
  'Middleweight',
  'Light Heavyweight',
  'Heavyweight',
  "Women's Strawweight",
  "Women's Flyweight",
  "Women's Bantamweight",
  "Women's Featherweight",
];
export const kinds = {
  all: 'All fights',
  decision: 'Decisions',
  knockout: 'Knockouts',
  submission: 'Submissions',
  disagreement: 'Disagreements',
};
export const defaults = {
  decision: '5c3c4bcc6c746ca0',
  knockout: 'cf5e8f98159c3971',
  submission: '3eea92e7f26fb05b',
};
export function flag(code) {
  return /^[A-Z]{2}$/.test(code || '')
    ? [...code].map((c) => String.fromCodePoint(127397 + c.charCodeAt(0))).join('')
    : '';
}
export function eventLabel(f) {
  return f.event.match(/^UFC \d+\b/)?.[0] || f.event;
}
export function result(f, model = false) {
  const winner = model ? f.verdict?.winner_side : f.official;
  return winner === 0 ? 'Draw' : f.sides[winner - 1]?.name || 'Unavailable';
}
export function tally(v) {
  return [
    Math.max(v.rounds_a, v.rounds_b),
    Math.min(v.rounds_a, v.rounds_b),
    ...(v.ties ? [v.ties] : []),
  ].join('–');
}
export function agreement(f) {
  return f.official === f.verdict?.winner_side;
}
export function technique(f) {
  return f.technique || f.method;
}
export function go(route) {
  window.location.hash = route;
}
