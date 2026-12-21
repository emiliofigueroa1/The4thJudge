'use strict';
const $ = (id) => document.getElementById(id);
const state = { pool: null, pair: [], data: null, filter: 'Key stats', editing: 0, version: 0 };
const photos = new Map();
const shortName = (name) => name.trim().split(' ').at(-1);
const initials = (name) => name[0] + shortName(name)[0];
const normalize = (s) =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f'’.-]/g, '')
    .toLowerCase();
const display = (n) => n.toFixed(3).replace(/0$/, '');
const labels = {
  knockdowns: 'Knockdowns', takedownsLanded: 'Successful takedowns',
  submissionAttempts: 'Submission attempts', reversals: 'Reversals',
  takedownAccuracy: 'Takedown accuracy', opponentAttackFailureRate: 'Opponent attacks unsuccessful',
  significantStrikesLanded: 'Significant strikes landed',
  significantStrikesAttempted: 'Significant strikes attempted',
  totalStrikesLanded: 'Total strikes landed',
  totalStrikesAttempted: 'Total strikes attempted',
  significantStrikeAccuracy: 'Significant strike accuracy',
  totalStrikeAccuracy: 'Total strike accuracy',
  significantStrikeAccuracyAtDistance: 'Accuracy at distance',
  significantStrikeAccuracyToHead: 'Head strike accuracy',
  controlTimeSeconds: 'Control time',
  takedownsAttempted: 'Takedown attempts',
  'priorDecisionWinRate()': 'Decision win rate',
  priorDecisionWinStreak: 'Decision win streak',
  priorDecisionWins: 'Decision wins',
  priorDecisionLosses: 'Decision losses',
  heightCm: 'Height',
  reachCm: 'Reach',
  ageAtFightYears: 'Age',
};
for (const [key, label] of Object.entries({
  ToHead: 'to head',
  ToBody: 'to body',
  ToLegs: 'to legs',
  AtDistance: 'at distance',
  OnGround: 'on ground',
  InClinch: 'in clinch',
})) {
  for (const verb of ['Landed', 'Attempted'])
    labels['significantStrikes' + verb + key] = 'Sig. strikes ' + verb.toLowerCase() + ' ' + label;
}
const keyStats = [
  'significantStrikesLanded',
  'significantStrikeAccuracy',
  'totalStrikesLanded',
  'significantStrikesLandedToHead',
  'significantStrikesLandedOnGround',
  'controlTimeSeconds',
  'takedownsAttempted',
  'priorDecisionWinRate()',
];
function category(k) {
  if (k.startsWith('control') || k.startsWith('takedown') || ['submissionAttempts','reversals'].includes(k)) return 'Grappling';
  if (k.includes('Strike') || ['knockdowns','opponentAttackFailureRate'].includes(k)) return 'Striking';
  return 'Profile';
}
function format(k, v) {
  if (v == null) return '—';
  if (k === 'controlTimeSeconds')
    return Math.floor(Math.round(v) / 60) + ':' + String(Math.round(v) % 60).padStart(2, '0');
  if (k.includes('Accuracy') || k.includes('Rate')) return (100 * v).toFixed(1) + '%';
  if (k.endsWith('Cm')) return Math.round(v) + ' cm';
  return category(k) === 'Profile' ? String(v) : v.toFixed(1);
}
function add(parent, tag, text, cls) {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  parent.append(n);
  return n;
}
async function api(path, args = {}) {
  const response = await fetch('/api/' + path + '?' + new URLSearchParams(args));
  if (!response.ok)
    throw Error('Matchup unavailable. Check that the rankings monitor has finished and try again.');
  return response.json();
}
function showError(e) {
  $('error').textContent = e.message;
  $('error').hidden = false;
}
function fitNames() {
  for (const span of document.querySelectorAll('.fighter span')) {
    const width = span.closest('.corner').clientWidth * (innerWidth <= 620 ? 0.84 : 0.54);
    span.style.transform = 'scaleX(' + Math.min(1, width / span.offsetWidth) + ')';
  }
}
function credits() {
  const box = $('credits');
  box.replaceChildren();
  for (const f of state.pair) {
    const photo = photos.get(f.id);
    if (photo?.profile) {
      const a = add(box, 'a', f.name + ' · UFC profile ↗');
      a.href = photo.profile;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      box.append('  ');
    }
  }
}
async function portrait(f, button) {
  if (!photos.has(f.id)) photos.set(f.id, await api('portrait', { id: f.id }).catch(() => ({})));
  if (button.dataset.id !== f.id) return;
  const photo = photos.get(f.id);
  if (!photo.src) return;
  const img = add(button, 'img', null, 'portrait');
  img.alt = '';
  img.referrerPolicy = 'no-referrer';
  img.onload = () => img.classList.add('ready');
  img.onerror = () => img.remove();
  img.src = photo.src;
  credits();
}
function card(f, i) {
  const button = $(i ? 'b' : 'a');
  if (button.dataset.id === f.id) return;
  button.dataset.id = f.id;
  button.replaceChildren();
  button.setAttribute('aria-label', 'Change ' + (i ? 'blue' : 'red') + ' fighter, ' + f.name);
  add(button, 'span', initials(f.name), 'initials');
  add(button, 'span', i ? 'BLUE CORNER' : 'RED CORNER', 'label');
  const name = add(button, 'span', null, 'fighter'),
    chunks = f.name.split(' ');
  add(name, 'span', chunks.length > 1 ? chunks.shift() : '');
  add(name, 'span', chunks.join(' '));
  add(button, 'span', f.count + ' fights', 'record');
  const change = add(button, 'span', 'Change fighter', 'change');
  change.insertAdjacentHTML('beforeend', '<svg><use href="#down"/></svg>');
  portrait(f, button);
}
function evaluate(data) {
  const [a, b] = data.fighters;
  const factors = data.weights.map((w) => {
    const k = w.variable,
      ax = a.earned[w.position],
      bx = b.earned[w.position];
    return { ...w, x: a.values[k], y: b.values[k], ax, bx, edge: Math.sign(ax - bx) };
  });
  return { factors, points: [a.score, b.score] };
}
function renderRows() {
  if (!state.data) return;
  const rows = $('stats');
  rows.replaceChildren();
  const names = $('names');
  names.replaceChildren();
  for (const text of [state.pair[0].name, 'Red · cap · blue', state.pair[1].name])
    add(names, 'span', text);
  const { filter } = state;
  let factors = state.data.factors;
  if (filter === 'Key stats') factors = keyStats.map((k) => factors.find((f) => f.variable === k));
  else if (filter !== 'All stats') factors = factors.filter((f) => category(f.variable) === filter);
  for (const f of factors) {
    const row = add(rows, 'div', null, 'row'),
      k = f.variable;
    function draw(v, side) {
      const cell = add(
        row,
        'div',
        null,
        'value ' + (side === 1 ? 'red' : 'blue') + (side === f.edge ? ' leader' : ''),
      );
      add(cell, 'b', format(k, v));
      const line = add(cell, 'div', null, 'track');
      add(line, 'i').style.width = (100 * (side === 1 ? f.ax : f.bx)) / (f.points || 1) + '%';
    }
    draw(f.x, 1);
    const title = add(row, 'span', labels[k] || k);
    add(
      title,
      'small',
      f.ax.toFixed(2) +
        '  /  ' +
        f.points.toFixed(2) +
        '  /  ' +
        f.bx.toFixed(2) +
        (f.preferred === 'Lower' ? ' · lower leads' : ''),
    );
    draw(f.y, -1);
  }
}
function render(data) {
  $('scaleName').textContent = data.weights.length + ' factors · 100 points each';
  state.data = evaluate(data);
  const [a, b] = state.data.points;
  $('scoreA').textContent = display(a);
  $('scoreB').textContent = display(b);
  $('meter').querySelector('i').style.width = a + '%';
  $('meter').querySelector('b').style.width = b + '%';
  $('pick').textContent = a === b ? 'Even matchup' : state.pair[a > b ? 0 : 1].name;
  data.fighters.forEach((f, i) => {
    $(i ? 'b' : 'a').querySelector('.record').textContent = f.record.some(Boolean)
      ? f.record.join('–') + '  ·  Decision W–L–D'
      : 'No recorded decisions';
    $(i ? 'eloB' : 'eloA').textContent = f.elo ? f.elo.rating.toFixed(1) : '—';
    $(i ? 'sampleB' : 'sampleA').textContent =
      f.measured +
      ' of ' +
      f.used +
      ' fights · ' +
      Math.floor(f.seconds / 60) +
      ':' +
      String(f.seconds % 60).padStart(2, '0') +
      ' analyzed';
  });
  const m = $('meetings');
  m.replaceChildren();
  const count = data.meetings.length;
  if (count) {
    const left = data.meetings.filter((r) => r.result === 'W').length,
      right = data.meetings.filter((r) => r.result === 'L').length;
    add(
      m,
      'b',
      'Prior decisions  ·  ' +
        left +
        '–' +
        right +
        (count - left - right ? '–' + (count - left - right) : ''),
    );
    m.append('  /  Last met by decision ' + data.meetings[0].date);
  } else add(m, 'b', 'No prior decision together');
  if (data.fighters.some((f) => f.measured < 3)) m.append('  ·  Small sample');
  renderRows();
}
async function compare() {
  const version = ++state.version;
  $('error').hidden = true;
  $('stage').hidden = false;
  $('stage').setAttribute('aria-busy', 'true');
  state.data = null;
  $('pick').textContent = 'Comparing…';
  for (const id of [
    'scoreA',
    'scoreB',
    'eloA',
    'eloB',
    'sampleA',
    'sampleB',
    'names',
    'stats',
    'meetings',
  ])
    $(id).replaceChildren();
  for (const el of $('meter').querySelectorAll('i,b')) el.style.width = '0%';
  state.pair.forEach(card);
  state.pair.forEach((f, i) => {
    $(i ? 'b' : 'a').querySelector('.record').textContent = f.count + ' fights';
  });
  fitNames();
  credits();
  const args = {
    division: state.pool.name,
    a: state.pair[0].id,
    b: state.pair[1].id,
    limit: $('period').value,
    model: $('version').value,
  };
  history.replaceState(null, '', '/predictor?' + new URLSearchParams(args));
  try {
    const data = await api('matchup', args);
    if (version === state.version) render(data);
  } catch (e) {
    if (version === state.version) {
      $('pick').textContent = 'Unavailable';
      showError(e);
    }
  } finally {
    if (version === state.version) $('stage').setAttribute('aria-busy', 'false');
  }
}
function listChoices() {
  const q = normalize($('query').value.trim()),
    box = $('results');
  box.replaceChildren();
  const matches = state.pool.fighters.filter(
    (f) =>
      f.id !== state.pair[1 - state.editing].id && normalize(f.name + ' ' + f.nickname).includes(q),
  );
  for (const f of matches) {
    const row = add(box, 'button');
    add(row, 'span', initials(f.name), 'badge');
    const label = add(row, 'span', f.name);
    add(
      label,
      'small',
      f.count + ' career fight' + (f.count === 1 ? '' : 's') + ' · Last in ' + f.last.slice(0, 4),
    );
    if (f.id === state.pair[state.editing].id) add(row, 'em', 'Selected');
    row.onclick = () => {
      state.pair[state.editing] = f;
      $('picker').close();
      compare();
    };
  }
  if (!matches.length) add(box, 'p', 'No other matches in this weight class.');
  box.scrollTop = 0;
}
function choose(i) {
  state.editing = i;
  $('pickerTitle').textContent = i ? 'Blue corner' : 'Red corner';
  $('pool').textContent =
    state.pool.name + ' · ' + state.pool.fighters.length + ' fighters with recorded fights';
  $('query').value = '';
  listChoices();
  $('picker').showModal();
  $('query').focus();
}
function setDivision(pool, args) {
  state.pool = pool;
  const byId = (id) => pool.fighters.find((f) => f.id === id);
  const byName = (name) => pool.fighters.find((f) => f.name === name);
  const regulars = pool.fighters.filter((f) => f.count >= 3);
  const first = byId(args?.get('a')) || byName('Max Holloway') || regulars[0] || pool.fighters[0];
  const second = [
    byId(args?.get('b')),
    byName('Dustin Poirier'),
    ...regulars,
    ...pool.fighters,
  ].find((f) => f && f.id !== first.id);
  state.pair = [first, second];
  compare();
}
async function init() {
  const pools = await api('divisions');
  if (!pools.length) throw Error('No divisions available. Run the collector first.');
  const args = new URLSearchParams(location.search);
  for (const pool of pools)
    $('division').add(new Option(pool.name + '  ·  ' + pool.limit + ' lb', pool.name));
  $('division').value =
    pools.find((p) => p.name === args.get('division'))?.name ||
    pools.find((p) => p.name === 'Lightweight')?.name ||
    pools[0].name;
  $('period').value = ['3', '5'].includes(args.get('limit')) ? args.get('limit') : '0';
  $('division').onchange = () => setDivision(pools.find((p) => p.name === $('division').value));
  $('a').onclick = () => choose(0);
  $('b').onclick = () => choose(1);
  $('close').onclick = () => $('picker').close();
  $('query').oninput = listChoices;
  $('swapSides').onclick = () => {
    state.pair.reverse();
    compare();
  };
  $('version').value = args.get('model') === 'couture' ? 'couture' : 'gracie';
  $('version').onchange = compare;
  $('period').onchange = compare;
  $('random').onclick = () => {
    const all = state.pool.fighters,
      sample = all.filter((f) => f.count >= 3);
    const choices = sample.length > 2 ? sample : all;
    const random = (list) => list[Math.floor(Math.random() * list.length)];
    const a = random(choices.filter((f) => f !== state.pair[0])),
      b = random(choices.filter((f) => f !== a));
    state.pair = [a, b];
    compare();
  };
  for (const button of $('filters').children)
    button.onclick = () => {
      state.filter = button.textContent;
      for (const item of $('filters').children) item.classList.toggle('chosen', item === button);
      renderRows();
    };
  window.addEventListener('resize', fitNames);
  setDivision(
    pools.find((p) => p.name === $('division').value),
    args,
  );
}
init().catch(showError);
