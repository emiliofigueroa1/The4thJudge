'use strict';
const $ = (id) => document.getElementById(id);
function el(tag, txt, cls) {
  const e = document.createElement(tag);
  if (txt != null) e.textContent = txt;
  if (cls) e.className = cls;
  return e;
}
function icon(name) {
  let s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'),
    u = document.createElementNS(s.namespaceURI, 'use');
  u.setAttribute('href', '#' + name);
  s.append(u);
  return s;
}
function btn(label, run, cls = 'textAction', symbol = '') {
  let b = el('button', label, cls);
  if (symbol) b.prepend(icon(symbol));
  b.onclick = () => Promise.resolve().then(run).catch(error);
  return b;
}
const modal = $('modal'),
  content = $('content'),
  divs = [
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
const ids = ['red', 'blue'],
  team = ['Red', 'Blue'];
let fighters = [],
  roster = new Map(),
  latest,
  release,
  mode = 'home',
  generation = 0,
  ticket = 0,
  roundCount = 3,
  selected = [],
  historical,
  lastSearch = '',
  lastDivision = '',
  historyPage = 0;
const fmt = (n) => (n == null ? '—' : Number(n).toFixed(2));
const flag = (f) =>
  f?.code && /^[A-Z]{2}$/.test(f.code)
    ? [...f.code].map((x) => String.fromCodePoint(x.charCodeAt(0) + 127397)).join('')
    : '';
const normalize = (s) =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
const record = (f) => [f.w, f.l, f.d].join('–') + (f.nc ? ' · ' + f.nc + ' NC' : '');
function error(e) {
  if (e.name === 'AbortError') return;
  const box = modal.open ? content : $('message');
  box.hidden = false;
  box.replaceChildren(
    el('p', e.message || 'Could not open the archive.'),
    btn('Reload', () => location.reload()),
  );
}
async function read(route) {
  const res = await fetch('/archive/' + route, {
    cache: 'no-store',
    credentials: 'omit',
    mode: 'same-origin',
  });
  if (!res.ok)
    throw Error(
      res.status === 404
        ? 'This record is unavailable.'
        : 'Could not load the local data. Try again shortly.',
    );
  const fresh = res.headers.get('X-Release-ID');
  if (release && fresh !== release)
    throw Error('The data has been updated. Reload for the new results.');
  release = fresh;
  return res.json();
}
function show(title) {
  $('heading').textContent = title;
  content.replaceChildren();
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  return ++ticket;
}
function close() {
  ticket++;
  modal.close();
}
$('closeModal').onclick = close;
modal.addEventListener('cancel', () => ticket++);
modal.onclick = (e) => {
  if (e.target === modal) {
    const r = modal.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) close();
  }
};
$('full').onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    $('full').hidden = true;
  }
};
if (!document.fullscreenEnabled) $('full').hidden = true;
$('help').onclick = () => {
  show('How it works');
  for (const [name, desc] of [
    [
      'Imaginary matchups',
      'Choose a division and two fighters who have competed there. Each projected round combines that fighter’s past scores for the same round in this division with one observation at their divisional career performance. That career score includes finishes. With no matching rounds, the career score stands alone.',
    ],
    [
      'Fight archive',
      'Browse recorded decisions. Each round goes to the higher score out of 100. The judges’ official cards are shown separately. Records count all eligible UFC fights in the archive, including finishes. Flags come from matched UFC event listings.',
    ],
    [
      'Elo rankings',
      'Each year shows the last available ratings through December 31, or the latest recorded event. A fighter needs three rated fights in that pool. The list includes retired fighters and keeps each division separate.',
    ],
    [
      'Controls',
      'Press Enter to start from the title screen. Escape closes a panel or returns home. Use your browser’s back and forward controls to revisit screens.',
    ],
  ]) {
    content.append(el('h3', name), el('p', desc, 'note'));
  }
  const a = el('a', 'Classic dashboard & API reference', 'textAction');
  a.href = '/classic';
  content.append(a);
};
function headshot(f, side) {
  const wrap = el('span', null, 'avatar ' + ids[side]),
    c = el('canvas');
  c.width = 52;
  c.height = 56;
  drawFighter(c, side);
  wrap.append(c);
  wrap.setAttribute('aria-hidden', 'true');
  if (f.photo) {
    const img = new Image();
    img.alt = '';
    img.referrerPolicy = 'no-referrer';
    img.onload = () => wrap.classList.add('ready');
    img.src = f.photo;
    wrap.append(img);
  }
  return wrap;
}
function nameplate(f, i, editable) {
  const b = $(ids[i]),
    copy = el('span');
  b.replaceChildren(headshot(f, i), copy);
  const small = el('small', [(flag(f) + ' UFC').trim(), record(f)].join('  '));
  small.title =
    (f.country ? f.country + ' · ' : '') + 'Current UFC archive record · wins, losses, draws';
  copy.append(
    el('em', editable ? 'Change fighter  ▾' : team[i] + ' corner'),
    el('strong', f.name),
    small,
  );
  b.setAttribute(
    'aria-label',
    (editable ? 'Change ' + team[i].toLowerCase() + ' fighter, ' : 'View record, ') + f.name,
  );
  b.onclick = () => (editable ? pick(i) : profile(f));
}
function profile(f) {
  show(f.name);
  const line = el('div', null, 'hit');
  line.append(headshot(f, 0), el('strong', [flag(f), f.country || '', record(f)].join(' ')));
  content.append(
    line,
    el('p', 'UFC archive record through ' + latest + ' · wins, losses, draws.', 'note'),
    el('p', f.divisions.join(' · '), 'note'),
    btn('View decisions', () => {
      lastSearch = f.name;
      lastDivision = '';
      historyPage = 0;
      return archivePicker(f.id);
    }),
  );
}
function restartJump() {
  for (const a of document.querySelectorAll('.actor'))
    for (const tween of a.getAnimations()) {
      tween.cancel();
      tween.play();
    }
}
function titleOf(f) {
  return f.event.replace(/^UFC Fight Night: /, '').replace(/^UFC (\d+): .*/, 'UFC $1');
}
function drawStage() {
  const hist = mode === 'history';
  $('setup').hidden = hist;
  $('event').hidden = !hist;
  if (hist) {
    const f = historical;
    $('event').replaceChildren(
      el('strong', f.event),
      el(
        'small',
        [
          f.date,
          f.division,
          f.method.replace('Decision - ', '') + ' decision',
          f.meetings > 1 ? 'Meeting ' + f.meeting + ' of ' + f.meetings : null,
        ]
          .filter(Boolean)
          .join(' · '),
      ),
    );
    $('actions').replaceChildren(
      btn('Choose fight', () => archivePicker(), 'outlined', 'archive'),
      btn('Scorecard', pastCard, 'gold', 'play'),
    );
    [f.first_id, f.second_id].forEach((k, i) => nameplate(roster.get(k), i, false));
  } else {
    $('actions').replaceChildren(
      btn(
        'Swap',
        () => {
          selected.reverse();
          drawStage();
        },
        'outlined',
        'swap',
      ),
      btn('Simulate fight', project, 'gold', 'play'),
    );
    selected.forEach((f, i) => nameplate(f, i, true));
  }
  restartJump();
}
const eligible = () => fighters.filter((f) => f.divisions.includes($('division').value));
function autoPair() {
  const list = eligible();
  selected =
    $('division').value === 'Lightweight'
      ? ['150ff4cc642270b9', '029eaff01e6bb8f0'].map((id) => roster.get(id))
      : list.slice(0, 2);
  if (!selected.every((f) => list.includes(f))) selected = list.slice(0, 2);
  drawStage();
}
$('division').onchange = autoPair;
for (const b of $('length').children)
  b.onclick = () => {
    roundCount = Number(b.textContent);
    for (const k of $('length').children) k.setAttribute('aria-pressed', String(k === b));
  };
function searchBox(placeholder) {
  const input = el('input');
  input.type = 'search';
  input.maxLength = 90;
  input.placeholder = placeholder;
  input.setAttribute('aria-label', placeholder);
  const row = el('div', null, 'picker'),
    hits = el('div', null, 'hits'),
    pager = el('div', null, 'pager');
  row.append(input);
  content.append(row, hits, pager);
  input.focus();
  input.onkeydown = (e) => {
    if (e.key === 'Enter') hits.querySelector('button')?.click();
  };
  return { row, input, hits, pager };
}
function paginate(pager, start, total, step, load) {
  const prev = btn('Previous', () => load(start - step)),
    next = btn('Next', () => load(start + step));
  prev.disabled = !start;
  next.disabled = start + step >= total;
  pager.replaceChildren(
    prev,
    el('span', total ? start + 1 + '–' + Math.min(start + step, total) + ' of ' + total : '0 results'),
    next,
  );
}
function pick(i) {
  show(team[i] + ' corner · ' + $('division').value);
  const { input, hits, pager } = searchBox('Search fighters or nicknames');
  function find(start = 0) {
    const q = normalize(input.value.trim()),
      list = eligible().filter(
        (f) => f !== selected[1 - i] && normalize(f.name + ' ' + (f.nickname || '')).includes(q),
      );
    hits.replaceChildren();
    modal.scrollTop = 0;
    for (const f of list.slice(start, start + 8)) {
      const b = btn(
        '',
        () => {
          selected[i] = f;
          close();
          drawStage();
        },
        'hit',
      );
      const info = el('span');
      info.append(
        el('strong', f.name + (selected[i] === f ? ' · Selected' : '')),
        el('small', flag(f) + ' UFC ' + record(f) + (f.nickname ? ' · ' + f.nickname : '')),
      );
      b.append(info);
      hits.append(b);
    }
    if (!list.length) hits.append(el('p', 'No other fighter matches in this division.', 'note'));
    paginate(pager, start, list.length, 8, find);
  }
  input.oninput = () => find();
  find();
}
function archivePicker(fighterId = '') {
  const request = show('Fight archive'),
    { row, input, hits, pager } = searchBox('Fighter, A vs B, event or ID');
  const d = el('select');
  d.setAttribute('aria-label', 'Filter by division');
  d.add(new Option('All divisions', ''));
  for (const v of [...divs, 'Other']) d.add(new Option(v, v));
  row.append(d);
  input.value = lastSearch;
  d.value = lastDivision;
  let timer,
    version = 0;
  async function list(start) {
    const v = ++version;
    lastSearch = input.value.trim();
    lastDivision = d.value;
    historyPage = start;
    modal.scrollTop = 0;
    hits.replaceChildren(el('p', 'Loading decisions…', 'note'));
    pager.replaceChildren();
    const data = await read(
      'fights?' +
        new URLSearchParams({
          search: lastSearch,
          fighter_id: fighterId,
          division: d.value,
          offset: start,
          limit: 8,
        }),
    );
    if (v !== version || ticket !== request) return;
    hits.replaceChildren();
    for (const f of data.items) {
      const hit = btn(
        '',
        () => {
          close();
          historical = f;
          const path = '#history/' + f.fight_id;
          if (location.hash === path) drawStage();
          else location.hash = path;
        },
        'hit',
      );
      const desc = el('span');
      desc.append(
        el('strong', f.first_name + ' vs ' + f.second_name),
        el(
          'small',
          [f.date, titleOf(f), f.division, f.meetings > 1 ? 'Meeting ' + f.meeting : '']
            .filter(Boolean)
            .join(' · '),
        ),
      );
      hit.append(desc);
      hits.append(hit);
    }
    if (!data.total)
      hits.append(
        el('p', 'No matching decisions. Try two surnames with “vs” or change division.', 'note'),
      );
    paginate(pager, start, data.total, 8, list);
  }
  input.oninput = () => {
    fighterId = '';
    version++;
    clearTimeout(timer);
    hits.replaceChildren();
    timer = setTimeout(() => {
      if (ticket === request) list(0).catch(error);
    }, 220);
  };
  d.onchange = () => {
    clearTimeout(timer);
    list(0).catch(error);
  };
  return list(historyPage);
}
function table(heads, rows, mark = false) {
  const t = el('table');
  for (const [i, values] of [heads, ...rows].entries()) {
    const tr = t.insertRow();
    values.forEach((v, j) =>
      tr.append(
        el(i ? 'td' : 'th', v ?? '—', i && j && mark && Number(v) > Number(values[3 - j]) ? 'best' : ''),
      ),
    );
  }
  return t;
}
function summary(pairs) {
  const s = el('div', null, 'summary');
  for (const [title, result] of pairs) {
    const item = el('div');
    item.append(el('span', title, 'tiny'), el('strong', result));
    s.append(item);
  }
  return s;
}
const winner = (names, a, b, even = 0) =>
  (a === b ? 'Draw' : names[a > b ? 0 : 1]) +
  ' · ' +
  Math.max(a, b) +
  '–' +
  Math.min(a, b) +
  (even ? ' · ' + even + ' even' : '');
function details(title, desc) {
  const d = el('details');
  d.append(el('summary', title), el('p', desc, 'note'));
  return d;
}
async function project() {
  const n = show('Imaginary scorecard'),
    division = $('division').value;
  content.append(el('p', 'Reading past performances…', 'note'));
  const profiles = await Promise.all(
    selected.map((f) => read('form/' + f.id + '?' + new URLSearchParams({ division }))),
  );
  if (n !== ticket) return;
  const names = selected.map((f) => f.name),
    scores = [],
    support = [],
    v = [0, 0, 0];
  for (let r = 1; r <= roundCount; r++) {
    const samples = [],
      values = profiles.map((f) => {
        const history = f.rounds.find((x) => x.round_no === r);
        samples.push(history?.samples || 0);
        return history
          ? (history.samples * history.average + f.performance) / (history.samples + 1)
          : f.performance;
      });
    const diff = values[0] - values[1];
    v[Math.abs(diff) < 1e-9 ? 2 : diff > 0 ? 0 : 1]++;
    scores.push(['R' + r, ...values.map(fmt)]);
    support.push(['R' + r, ...samples]);
  }
  content.replaceChildren(
    summary([['Projected winner', winner(names, ...v)]]),
    el('p', division + ' · Simulated decision · Each round out of 100', 'note'),
  );
  const heads = ['Round', ...names],
    grid = table(heads, scores, true);
  const method = details(
    'How these rounds were projected',
    'Each round averages this fighter’s scores for that round in ' +
      division +
      ' decisions, plus one observation at their career performance in this division. That baseline includes finishes. With no round samples, the baseline supplies the entire score. This is a historical comparison, not a probability.',
  );
  method.append(
    table(['Samples', ...names], support),
    el(
      'p',
      profiles
        .map(
          (p, i) =>
            names[i] + ' · ' + p.bouts + ' divisional fights · ' + fmt(p.performance) + ' baseline',
        )
        .join(' / '),
      'note',
    ),
  );
  content.append(grid, method, btn('Back to fighters', close));
}
async function pastCard() {
  const f = historical,
    n = show('Historical scorecard'),
    path = 'fights/' + f.fight_id + '/';
  content.append(el('p', 'Reading round history…', 'note'));
  const [s, j, r] = await Promise.all(
    ['statistical-scorecard', 'judges', 'rounds'].map((k) => read(path + k)),
  );
  if (n !== ticket) return;
  const names = [f.first_name, f.second_name],
    heads = ['Round', ...names],
    v = s.verdict,
    rounds = Array.from({ length: f.end_round }, (_, i) => i + 1);
  const official = f.first_result === 'W' ? names[0] : f.second_result === 'W' ? names[1] : 'Draw';
  const box = el('div'),
    tabs = el('div', null, 'tabs');
  const views = {
    Model: () => {
      box.append(
        el('p', 'Model scores out of 100 · ' + f.date, 'note'),
        table(
          heads,
          rounds.map((a) => [
            'R' + a,
            ...[1, 2].map((b) => fmt(s.items.find((x) => x.round_no === a && x.side === b)?.score)),
          ]),
          true,
        ),
      );
    },
    Judges: () => {
      const state = j.evidence?.status;
      const messages = {
        sheet_reviewed: 'Checked against the original UFC scorecard.',
        compared: 'Panel checked against published totals.',
        review: 'Judge assignments or totals under review.',
        unavailable: 'No verified scorecard available.',
        totals_only: 'Only totals are available.',
        single_source: 'One source available.',
      };
      box.append(el('p', messages[state] || 'Recorded judge totals', 'note'));
      if (j.items.length)
        box.append(
          table(
            ['Judge', ...names],
            j.items.map((a) => [a.judge, a.first_total, a.second_total]),
            true,
          ),
        );
      for (const a of j.items) {
        const rows = j.rounds.filter((x) => x.judge === a.judge);
        if (rows.length)
          box.append(
            el('h3', a.judge),
            table(
              heads,
              rows.map((x) => ['R' + x.round_no, x.first, x.second]),
              true,
            ),
          );
      }
      for (const [key, label] of [
        ['sheet', 'Original scorecard'],
        ['article', 'UFC results'],
        ['mma', 'MMA Decisions'],
      ]) {
        const url = j.evidence?.links?.[key];
        if (!url || !/^https:\/\/(www\.)?(ufc\.com|mmadecisions\.com)\//.test(url)) continue;
        const a = el('a', label);
        a.href = url;
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        const p = el('p', null, 'note');
        p.append(a);
        box.append(p);
      }
    },
    Stats: () => {
      for (const a of rounds) {
        const pair = [1, 2].map((side) => r.items.find((x) => x.round_no === a && x.side === side));
        const stats = [
          ['Significant', 'significant_landed'],
          ['Total strikes', 'total_landed'],
          ['Head', 'head_landed'],
          ['Body', 'body_landed'],
          ['Leg', 'leg_landed'],
          ['Distance', 'distance_landed'],
          ['Clinch', 'clinch_landed'],
          ['Ground', 'ground_landed'],
          ['Knockdowns', 'knockdowns'],
          ['Takedowns', 'takedowns_landed'],
          ['Reversals', 'reversals'],
          ['Control (s)', 'control_seconds'],
        ];
        box.append(
          el('h3', 'Round ' + a),
          table(
            ['Landed / time', ...names],
            stats.map(([label, key]) => [label, ...pair.map((p) => p?.[key])]),
          ),
        );
      }
    },
  };
  function draw(label) {
    box.replaceChildren();
    for (const b of tabs.children) b.classList.toggle('on', b.textContent === label);
    views[label]();
  }
  for (const label of Object.keys(views)) tabs.append(btn(label, () => draw(label), ''));
  content.replaceChildren(
    summary([
      ['Official', official],
      ['Model', v ? winner(names, v.rounds_a, v.rounds_b, v.ties) : 'Unavailable'],
    ]),
    tabs,
    box,
  );
  draw('Model');
}
let boardTicket = 0;
async function rankings() {
  const n = ++boardTicket,
    grid = $('boards'),
    div = $('pool').value;
  grid.replaceChildren(el('p', 'Reading rating history…'));
  $('cutoff').textContent = '';
  const b = await read('boards?year=' + $('year').value);
  if (n !== boardTicket) return;
  $('cutoff').textContent =
    'Through ' +
    b.through +
    '  ·  Top 15 per division  ·  Minimum three rated fights  ·  Includes inactive fighters';
  grid.classList.toggle('single', !!div);
  grid.replaceChildren();
  for (const item of div ? [div] : ['ALL', ...divs]) {
    const rows = b.items.filter((f) => f.division === item);
    if (!rows.length && !div) continue;
    const tile = el('section', null, 'board'),
      title = el('h2', item === 'ALL' ? 'Overall' : item);
    title.append(el('small', 'ELO'));
    tile.append(title);
    if (!rows.length) tile.append(el('p', 'No eligible fighters in this division yet.', 'note'));
    for (const row of rows) {
      const f = roster.get(row.fighter_id),
        b = btn('', () => profile(f), '');
      b.append(
        el('span', String(row.rank).padStart(2, '0')),
        el('span', f.name),
        el('b', row.rating.toFixed(1)),
      );
      b.title = row.bouts + ' rated fights · Open fighter record';
      tile.append(b);
    }
    grid.append(tile);
  }
}
$('year').onchange = $('pool').onchange = () => rankings().catch(error);
async function loadRoster() {
  if (fighters.length) return;
  const list = await read('roster');
  latest = list.latest;
  fighters = list.items;
  for (const f of fighters) {
    f.divisions = f.divisions.split(',');
    roster.set(f.id, f);
  }
  $('pool').replaceChildren(new Option('All divisions', ''), new Option('Overall', 'ALL'));
  $('division').replaceChildren();
  for (const d of divs) {
    if (fighters.filter((f) => f.divisions.includes(d)).length > 1) $('division').add(new Option(d, d));
    $('pool').add(new Option(d, d));
  }
  $('division').value = 'Lightweight';
  $('year').replaceChildren();
  for (let y = Number(latest.slice(0, 4)); y >= 2012; y--) $('year').add(new Option(y, y));
}
async function route() {
  const g = ++generation;
  close();
  $('message').hidden = true;
  window.scrollTo(0, 0);
  let [key, id] = location.hash.slice(1).split('/');
  if (!key && new URLSearchParams(location.search).get('fight')) {
    key = 'history';
    id = new URLSearchParams(location.search).get('fight');
  }
  mode = ['match', 'history', 'elo'].includes(key) ? key : 'home';
  const page = mode === 'match' || mode === 'history' ? 'stage' : mode;
  document.body.dataset.page = page;
  for (const name of ['home', 'stage', 'elo']) $(name).hidden = page !== name;
  for (const a of document.querySelectorAll('nav a'))
    a.classList.toggle('current', a.hash === '#' + mode);
  if (mode === 'home') return;
  await loadRoster();
  if (g !== generation) return;
  if (mode === 'elo') return rankings();
  if (mode === 'history') {
    const target = id || historical?.fight_id || 'cd3bb8a2824fbf22';
    if (historical?.fight_id !== target) {
      const response = await read('fights?limit=1&search=' + encodeURIComponent(target));
      if (g !== generation) return;
      if (!response.items.length) throw Error('This decision is unavailable.');
      historical = response.items[0];
    }
    drawStage();
    if (!id) await archivePicker();
    return;
  }
  if (!selected.length) autoPair();
  else drawStage();
}
document.addEventListener('keydown', (e) => {
  if (modal.open || e.defaultPrevented) return;
  if (e.key === 'Enter' && mode === 'home' && e.target === document.body) location.hash = 'match';
  if (e.key === 'Escape' && mode !== 'home' && !document.fullscreenElement) location.hash = 'home';
});
window.addEventListener('hashchange', () => route().catch(error));
route().catch(error);
