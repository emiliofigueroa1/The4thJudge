'use client';
import { useState, useEffect } from 'react';
import { leaveLab } from '../app/apex/session';
import { saveLocalReview } from '../app/reviews';
import { factors, clock } from '../lib/analytics.mjs';
import { Masthead } from './Masthead';
const names = {
  ...factors,
  body_landed: 'Body strikes',
  head_landed: 'Head strikes',
  leg_landed: 'Leg strikes',
};
const keys = Object.keys(factors);
const modes = { archive: 'Archive', forward: 'Walk-forward' };
const full = 63;
const num = (x) => x.toLocaleString('en-US');
const pct = (a, n) => (n ? ((100 * a) / n).toFixed(2) + '%' : '‒');
const signed = (x) => (x == null ? '‒' : (x > 0 ? '+' : '') + x.toFixed(2));
const range = (x) => (x?.low == null ? 'Unavailable' : signed(x.low) + ' to ' + signed(x.high));
const title = (m) =>
  m === 63
    ? 'All six factors'
    : keys.filter((_, i) => !(m & (1 << i))).length === 1
      ? 'Without ' + factors[keys.find((_, i) => !(m & (1 << i)))].toLowerCase()
      : 'Experiment ' + m;
const selection = (m) =>
  keys
    .filter((_, i) => m & (1 << i))
    .map((k) => factors[k])
    .join(' · ');
const call = (row, id) => (id === 0 ? 'Draw' : id === 1 ? row.red : row.blue);
function useLab(params, rev = 0) {
  const query = new URLSearchParams(params).toString();
  const [result, set] = useState({});
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/apex?' + query, { cache: 'no-store', signal: controller.signal })
      .then(async (res) => {
        const value = await res.json();
        if (!res.ok) throw Error(value.message);
        if (!controller.signal.aborted) set({ query, data: value });
      })
      .catch((e) => {
        if (!controller.signal.aborted) set({ query, error: e.message });
      });
    return () => controller.abort();
  }, [query, rev]);
  return result.query === query ? result : {};
}
function Findings({ alert: a }) {
  if (a.kind === 'omit')
    return (
      <>
        <h3>Remove {names[a.detail].toLowerCase()}</h3>
        <p>
          {num(a.n)} archived verdicts change. Walk-forward agreement shifts by {signed(a.delta)}{' '}
          percentage points.
        </p>
      </>
    );
  if (a.kind === 'sensitivity')
    return (
      <>
        <h3>{num(a.n)} decisions turn on one unit</h3>
        <p>
          Removing one non-time unit in a single round changes {pct(a.n, a.delta)} of model calls,
          including ties.
        </p>
      </>
    );
  if (a.kind === 'evidence')
    return (
      <>
        <h3>
          {a.n} of {a.delta} adjustments lack clear support
        </h3>
        <p>
          The estimated change in next-round error did not show a clear improvement in both resampling
          tests.
        </p>
      </>
    );
  if (a.kind === 'response')
    return (
      <>
        <h3>Investigate {names[a.detail]}</h3>
        <p>
          Both resampling checks show an improvement. Inspect the samples before drawing a conclusion.
        </p>
      </>
    );
  return (
    <>
      <h3>{title(a.mask)} merits a closer look</h3>
      <p>
        {signed(a.delta)} percentage points across {num(a.n)} held-out decisions. Exploratory only.
      </p>
    </>
  );
}
function Review({ lab, item, refresh }) {
  const prior = lab.reviews.find((r) => r.item === item);
  const [note, write] = useState(prior?.note || ''),
    [status, choose] = useState(prior?.status || 'pending'),
    [confirm, check] = useState(false),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState('');
  const approve = status === 'approved';
  async function save() {
    setBusy(true);
    try {
      const ok = await saveLocalReview({
        kind: 'review',
        release: lab.release,
        item,
        status,
        note,
        confirm,
        previous: prior?.stamp ?? 0,
      });
      if (ok) {
        refresh();
        setMessage('Saved on this computer.');
        check(false);
      } else setMessage('Could not save. Refresh to check for a newer review or release.');
    } catch {
      setMessage('Local save failed. Please retry.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="axReview">
      <label>
        Review status
        <select
          value={status}
          onChange={(e) => {
            choose(e.target.value);
            check(false);
            setMessage('');
          }}
        >
          <option value="pending">Pending</option>
          <option value="retest">Retest</option>
          <option value="rejected">Rejected</option>
          <option value="approved">Approved for follow-up</option>
        </select>
      </label>
      <label>
        Review note
        <textarea
          value={note}
          maxLength={500}
          onChange={(e) => {
            write(e.target.value);
            check(false);
          }}
          placeholder="Why accept, reject or retest this result?"
        />
      </label>
      {approve && (
        <label className="axCheck">
          <input type="checkbox" checked={confirm} onChange={(e) => check(e.target.checked)} />I reviewed
          the evidence and approve this finding for follow-up. A note is required.
        </label>
      )}
      <div className="axLine">
        <button
          className="axPrimary"
          disabled={busy || (approve && (!note.trim() || !confirm))}
          onClick={save}
        >
          {busy ? 'Saving…' : 'Save review'}
        </button>
        <small role="status">{message || 'Local only. No scoring change or Git push.'}</small>
      </div>
    </div>
  );
}
function Queue({ lab, refresh, inspect }) {
  const [filter, set] = useState('all'),
    [open, toggle] = useState('');
  const items = [
    ...lab.alerts,
    ...lab.reviews
      .filter((x) => x.item.startsWith('config-'))
      .map((x) => ({ kind: 'config', mask: Number(x.item.slice(7)), id: x.item })),
  ];
  const get = (a) => lab.reviews.find((x) => x.item === a.id);
  const visible = items.filter((a) => filter === 'all' || filter === (get(a)?.status || 'pending'));
  return (
    <section className="axPanel">
      <div className="axLine">
        <h2>Review queue</h2>
        <select aria-label="Review status filter" value={filter} onChange={(e) => set(e.target.value)}>
          {['all', 'pending', 'approved', 'retest', 'rejected'].map((k) => (
            <option key={k} value={k}>
              {k === 'all' ? 'All findings' : k[0].toUpperCase() + k.slice(1)}
            </option>
          ))}
        </select>
      </div>
      <p>
        Java flags changes on each data build. Review decisions belong to this dataset and stay on this
        computer.
      </p>
      {!visible.length && <p>No matching findings.</p>}
      {visible.map((a) => (
        <article className="axFinding" key={a.id}>
          <div className="axLine">
            <div>
              {a.kind === 'config' ? (
                <>
                  <h3>{title(a.mask)}</h3>
                  <p>{selection(a.mask)}</p>
                </>
              ) : (
                <Findings alert={a} />
              )}
            </div>
            <span className={'axTag ' + (get(a)?.status || 'pending')}>
              {get(a)?.status || 'pending'}
            </span>
          </div>
          {get(a)?.note && <p className="axNote">{get(a).note}</p>}
          <div className="axBtns">
            <button onClick={() => inspect(a)}>Inspect evidence ↗</button>
            <button onClick={() => toggle(open === a.id ? '' : a.id)}>
              {open === a.id ? 'Close review' : get(a) ? 'Edit review' : 'Review'}
            </button>
          </div>
          {open === a.id && <Review {...{ lab, refresh }} item={a.id} />}
        </article>
      ))}
    </section>
  );
}
function Comparison({ rows, label }) {
  return (
    <div className="axTable">
      <table>
        <thead>
          <tr>
            <th>{label}</th>
            <th>Bouts</th>
            <th>All six</th>
            <th>Test</th>
            <th>Stable</th>
            <th>Judge rounds</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label}>
              <td>{r.label.replace('Decision - ', '')}</td>
              <td>{num(r.n)}</td>
              <td>{pct(r.base, r.n)}</td>
              <td className="mint">{pct(r.hits, r.n)}</td>
              <td>{pct(r.n - r.sensitive, r.n)}</td>
              <td>{pct(r.matched, r.cards)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Timeline({ rows }) {
  const diff = rows.map((r) => (100 * (r.hits - r.base)) / r.n);
  const scale = Math.max(1, ...diff.map(Math.abs));
  return (
    <div className="axTrend">
      {rows.map((row, i) => (
        <div key={row.label} title={row.label + ' · ' + signed(diff[i]) + ' percentage points'}>
          <small>{signed(diff[i])}</small>
          <div>
            <i
              style={{
                height: Math.max(1, (Math.abs(diff[i]) * 46) / scale) + '%',
                ...(diff[i] >= 0 ? { bottom: '50%' } : { top: '50%', background: 'var(--rose)' }),
              }}
            />
          </div>
          <span>{row.label}</span>
        </div>
      ))}
    </div>
  );
}
function Experiment({ lab, mask, setMask, phase, setPhase, refresh, filter, setFilter }) {
  const [offset, page] = useState(0),
    [slice, group] = useState('years'),
    [allYears, showAllYears] = useState(false);
  const { data: d, error } = useLab({ release: lab.release, mask, phase, filter, offset });
  const row = lab.summary.find((x) => x.mask === mask && x.phase === phase);
  const base = lab.summary.find((x) => x.mask === 63 && x.phase === phase);
  const ci = lab.intervals.find((i) => i.kind === 'configuration' && Number(i.item) === mask);
  function select(m) {
    setMask(m);
    setFilter(m === 63 ? 'sensitive' : 'changed');
    page(0);
  }
  function choosePhase(k) {
    setPhase(k);
    page(0);
  }
  if (!row || !base)
    return (
      <section className="axPanel">
        No comparable fights.{' '}
        <button
          onClick={() => {
            select(63);
            choosePhase('archive');
          }}
        >
          Reset
        </button>
      </section>
    );
  const delta = (100 * (row.hits - row.base)) / row.n;
  return (
    <>
      <div className="axGrid">
        <section className="axPanel">
          <div className="axLine">
            <h2>Scoring factors</h2>
            <button className="axText" onClick={() => select(63)}>
              Reset
            </button>
          </div>
          <p>Toggle a factor to recalculate verdicts.</p>
          <div className="axFactors">
            {keys.map((key, i) => {
              const active = !!(mask & (1 << i));
              return (
                <button
                  key={key}
                  role="switch"
                  aria-checked={active}
                  disabled={active && mask === 1 << i}
                  onClick={() => select(mask ^ (1 << i))}
                >
                  <span>{factors[key]}</span>
                  <i />
                </button>
              );
            })}
          </div>
          <small>
            {mask === 63 ? 'Baseline' : title(mask)} · {keys.filter((_, i) => mask & (1 << i)).length} of
            6 active
          </small>
        </section>
        <section className="axPanel axResult">
          <div className="axLine">
            <h2>Verdict comparison</h2>
            <div className="axToggle">
              {Object.entries(modes).map(([k, v]) => (
                <button key={k} aria-pressed={phase === k} onClick={() => choosePhase(k)}>
                  {v}
                </button>
              ))}
            </div>
          </div>
          <p>
            {phase === 'archive'
              ? 'Agreement with official decisions'
              : 'Official agreement after refitting before each year since 2018'}
          </p>
          <div className="axMeters" aria-live="polite">
            {[
              ['Baseline', row.base],
              ['Test', row.hits],
            ].map(([k, v]) => (
              <div key={k}>
                <span>{k}</span>
                <div>
                  <i style={{ width: pct(v, row.n) }} />
                </div>
                <strong>{pct(v, row.n)}</strong>
              </div>
            ))}
          </div>
          <div className="axNumbers">
            {[
              [row.changed, 'Changed'],
              [row.resolved, 'Resolved'],
              [row.introduced, 'Introduced'],
              [row.sensitive, 'Sensitive'],
            ].map(([v, label]) => (
              <div key={label}>
                <strong>{num(v)}</strong>
                <small>{label}</small>
              </div>
            ))}
          </div>
          <p>
            {num(row.n)} decisions · {pct(row.n - row.sensitive, row.n)} stable · {signed(delta)} pp vs
            baseline
            {base.n > row.n && <> · {num(base.n - row.n)} excluded</>}
          </p>
          {mask !== 63 && ci && <p>Walk-forward 95% interval · {range(ci)} pp</p>}
          <div className="axBtns">
            <button
              onClick={() => {
                setFilter(mask === 63 ? 'sensitive' : 'changed');
                page(0);
                document.getElementById('caseList')?.scrollIntoView();
              }}
            >
              Inspect fights
            </button>
            <button
              onClick={() => {
                choosePhase('forward');
                group('years');
                document.getElementById('breakdown')?.scrollIntoView();
              }}
            >
              Yearly tests
            </button>
          </div>
        </section>
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : !d ? (
        <p>Reading decisions…</p>
      ) : (
        <>
          <section className="axPanel" id="breakdown">
            <div className="axLine">
              <h2>{phase === 'forward' ? 'Walk-forward tests' : 'Archive breakdown'}</h2>
              <div className="axToggle">
                {Object.entries({ years: 'Year', divisions: 'Division', methods: 'Decision type' }).map(
                  ([k, t]) => (
                    <button key={k} aria-pressed={slice === k} onClick={() => group(k)}>
                      {t}
                    </button>
                  ),
                )}
              </div>
            </div>
            <p>
              Official agreement by group. Stability measures whether removing one non-time unit can
              change the verdict. Judge rounds count each available judge’s vote separately.
            </p>
            {phase === 'forward' && slice === 'years' && mask !== 63 && (
              <>
                <h3>Agreement change in percentage points</h3>
                <Timeline rows={d.years} />
              </>
            )}
            <Comparison
              rows={slice === 'years' ? d.years.slice(allYears ? 0 : -6).reverse() : d[slice]}
              label={{ years: 'Year', divisions: 'Division', methods: 'Method' }[slice]}
            />
            {slice === 'years' && d.years.length > 6 && (
              <button
                className="axText axYears"
                aria-expanded={allYears}
                onClick={() => showAllYears((v) => !v)}
              >
                {allYears ? 'Show latest six years' : 'Show all ' + d.years.length + ' years'}
              </button>
            )}
          </section>
          <section id="caseList" className="axPanel">
            <div className="axLine">
              <h2>Fight evidence · {num(d.total)}</h2>
              <select
                aria-label="Fight filter"
                value={filter}
                onChange={(e) => {
                  setFilter(e.target.value);
                  page(0);
                }}
              >
                {['changed', 'sensitive', 'resolved', 'introduced'].map((x) => (
                  <option key={x} value={x}>
                    {x[0].toUpperCase() + x.slice(1)}
                  </option>
                ))}
              </select>
            </div>
            <p>
              Changed includes draws. Resolved and introduced refer to disagreements with official
              results. Open a fight to see the original archived score.
            </p>
            {d.cases.map((c) => (
              <a className="axCase" href={'/#fight/' + c.fight_id} key={c.fight_id}>
                <div>
                  <strong>
                    {c.red} vs {c.blue}
                  </strong>
                  <small>
                    {c.day} · {c.division}
                  </small>
                </div>
                <div>
                  <span>
                    {c.side === c.baseline ? 'Unchanged · ' : call(c, c.baseline) + ' → '}
                    <b>{call(c, c.side)}</b>
                  </span>
                  <small>Official · {call(c, c.official)}</small>
                </div>
                <span>↗</span>
              </a>
            ))}
            {d.total === 0 && <p>No fights match this selection.</p>}
            {d.total > 8 && (
              <div className="axLine axPager">
                <button disabled={!offset} onClick={() => page(offset - 8)}>
                  Previous
                </button>
                <span>
                  {offset + 1}–{Math.min(d.total, offset + 8)} of {d.total}
                </span>
                <button disabled={offset + 8 >= d.total} onClick={() => page(offset + 8)}>
                  Next
                </button>
              </div>
            )}
          </section>
        </>
      )}
      <section className="axPanel">
        <h2>Review this configuration</h2>
        <p>{selection(mask)}</p>
        <Review key={mask} {...{ lab, refresh }} item={'config-' + mask} />
      </section>
    </>
  );
}
function Reliability({ lab, inspect }) {
  const [cluster, set] = useState('event');
  const configs = lab.intervals
    .filter((i) => i.kind === 'configuration' && i.item !== '63')
    .sort((a, b) => b.gain - a.gain);
  return (
    <>
      <section className="axPanel">
        <div className="axLine">
          <h2>Next-round evidence</h2>
          <div className="axToggle">
            {['event', 'fighter'].map((x) => (
              <button key={x} aria-pressed={cluster === x} onClick={() => set(x)}>
                {x === 'event' ? 'By event' : 'By fighter'}
              </button>
            ))}
          </div>
        </div>
        <p>
          Adjustments learned before 2022 were checked against later completed rounds. Positive values
          mean a smaller absolute error in significant strikes. Resampling whole groups 10,000 times
          gives the 95% ranges below.
        </p>
        <div className="axTable">
          <table>
            <thead>
              <tr>
                <th>Opponent action</th>
                <th>Cases</th>
                <th>Groups</th>
                <th>Gain</th>
                <th>95% interval</th>
                <th>Signal</th>
              </tr>
            </thead>
            <tbody>
              {lab.intervals
                .filter((i) => i.kind === cluster)
                .map((r) => (
                  <tr key={r.item}>
                    <td>{names[r.item]}</td>
                    <td>{r.n}</td>
                    <td>{r.clusters}</td>
                    <td>{signed(r.gain)}</td>
                    <td>{range(r)}</td>
                    <td>
                      {r.low > 0 ? 'Improved' : r.high != null && r.high < 0 ? 'Worse' : 'Unclear'}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <p>
          Only pairs of complete rounds with at least three historical comparisons qualify. These
          comparisons cannot isolate cause and effect.
        </p>
      </section>
      <section className="axPanel">
        <h2>Configuration tests</h2>
        <p>
          Annual refits from 2018 onward. Agreement differences versus all six factors use the same
          eligible decisions. The intervals resample events and hold fitted models fixed. With 62
          alternatives, these are exploratory findings. An apparent gain still needs a fresh test.
        </p>
        {configs.map((r) => (
          <button
            className="axConfig"
            key={r.item}
            onClick={() => inspect({ mask: Number(r.item), kind: 'candidate' })}
          >
            <div>
              <b>{title(Number(r.item))}</b>
              <small>{selection(Number(r.item))}</small>
            </div>
            <div>
              <b>{signed(r.gain)} pp</b>
              <small>{range(r)} pp</small>
            </div>
            <span>↗</span>
          </button>
        ))}
      </section>
    </>
  );
}
function Blind({ lab, refresh }) {
  const [name, setName] = useState(''),
    [id, choose] = useState(1),
    [votes, setVotes] = useState({}),
    [confidence, rate] = useState('Medium'),
    [error, warn] = useState(''),
    [busy, saving] = useState(false);
  const { data, error: err } = useLab({ case: id, release: lab.release });
  const records = lab.ballots.filter((b) => b.reviewer.toLowerCase() === name.toLowerCase());
  const saved = records.find((b) => b.case_no === id);
  const count = (data?.rounds.length || 0) / 2;
  function move(to) {
    choose(to);
    setVotes({});
    rate('Medium');
    warn('');
  }
  async function submit() {
    saving(true);
    try {
      const ok = await saveLocalReview({
        kind: 'ballot',
        release: lab.release,
        id,
        reviewer: name,
        confidence,
        votes: Array.from({ length: count }, (_, i) => votes[i]).join(''),
      });
      if (ok) {
        refresh();
        warn('');
      } else warn('Could not save. Check the reviewer ID and refresh the page.');
    } catch {
      warn('Could not save this review.');
    } finally {
      saving(false);
    }
  }
  const decided = records.filter((x) => x.choice !== 'Unsure');
  return (
    <section className="axPanel">
      <div className="axLine">
        <h2>Blind round review</h2>
        <span className="axTag">
          Case {id} / {lab.blindCount}
        </span>
      </div>
      <p>
        Judge the recorded actions without fighter names, model points or official results. The sample
        deliberately includes disagreements. This is an exploratory statistics review, not a video
        judgment.
      </p>
      <div className="axLine axPager">
        <label>
          Local reviewer ID{' '}
          <input
            placeholder="e.g. reviewer1"
            maxLength={24}
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              setVotes({});
              warn('');
            }}
          />
        </label>
        <div className="axBtns">
          <button disabled={id === 1 || busy} onClick={() => move(id - 1)}>
            Previous
          </button>
          <button disabled={id === lab.blindCount || busy} onClick={() => move(id + 1)}>
            Next
          </button>
        </div>
      </div>
      <p>
        {records.length} reviewed · {decided.length} conclusive · Model matches{' '}
        {pct(decided.filter((x) => x.choice === x.model).length, decided.length)} · Official matches{' '}
        {pct(decided.filter((x) => x.choice === x.official).length, decided.length)}
      </p>
      {err ? (
        <p>{err}</p>
      ) : !data ? (
        <p>Loading…</p>
      ) : saved ? (
        <div className="axNote">
          <h3>Saved · {saved.confidence} confidence</h3>
          <p>
            Your call · {saved.choice}　 Model · {saved.model}　 Official · {saved.official}
          </p>
          <p>
            Rounds ·{' '}
            {[...saved.votes].map((x) => (x === 'T' ? 'Tie' : x === '?' ? 'Unsure' : x)).join(' / ')}
          </p>
        </div>
      ) : (
        <>
          <div className="axBallots">
            {Array.from({ length: count }, (_, i) => {
              const pair = data.rounds.filter((r) => r.round_no === i + 1);
              return (
                <section key={i}>
                  <h3>
                    Round {i + 1} · {clock(pair[0].seconds)}
                  </h3>
                  <table>
                    <thead>
                      <tr>
                        <th>Action</th>
                        <th>A</th>
                        <th>B</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries({
                        ...factors,
                        head_landed: 'Head',
                        body_landed: 'Body',
                        leg_landed: 'Legs',
                      }).map(([k, label]) => (
                        <tr key={k}>
                          <td>{label}</td>
                          {pair.map((x) => (
                            <td key={x.corner}>
                              {k === 'control_seconds'
                                ? clock(x[k])
                                : k === 'other_landed'
                                  ? x.total_landed == null || x.significant_landed == null
                                    ? '‒'
                                    : x.total_landed - x.significant_landed
                                  : (x[k] ?? '‒')}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="axToggle">
                    {Object.entries({ A: 'A', B: 'B', T: 'Tie', '?': 'Unsure' }).map(([k, t]) => (
                      <button
                        key={k}
                        aria-pressed={votes[i] === k}
                        onClick={() => setVotes({ ...votes, [i]: k })}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                </section>
              );
            })}
          </div>
          <p>
            Head, body and legs are subsets of significant strikes. Unsure on any round leaves the case
            inconclusive. One locked ballot per case and reviewer ID.
          </p>
          <div className="axLine axPager">
            <label>
              Confidence{' '}
              <select value={confidence} onChange={(e) => rate(e.target.value)}>
                {['Low', 'Medium', 'High'].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            <button
              className="axPrimary"
              disabled={
                busy ||
                !count ||
                Object.keys(votes).length !== count ||
                !/^[a-zA-Z0-9_-]{1,24}$/.test(name)
              }
              onClick={submit}
            >
              Save & reveal
            </button>
          </div>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export default function Apex() {
  const [rev, bump] = useState(0),
    [tab, setTab] = useState('Experiments'),
    [mask, setMask] = useState(full),
    [phase, setPhase] = useState('archive'),
    [filter, setFilter] = useState('sensitive');
  const { data: lab, error } = useLab({}, rev);
  const refresh = () => bump((n) => n + 1);
  const base = lab?.summary.find((r) => r.phase === 'archive' && r.mask === full);
  const pending = lab?.alerts.filter(
    (a) => !lab.reviews.some((r) => r.item === a.id && r.status !== 'pending'),
  ).length;
  function inspect(a) {
    if (['response', 'evidence'].includes(a.kind)) setTab('Reliability');
    else {
      setPhase(a.kind === 'candidate' ? 'forward' : 'archive');
      setMask(a.mask);
      setFilter(a.mask === 63 ? 'sensitive' : 'changed');
      setTab('Experiments');
    }
    document.getElementById('labTabs')?.scrollIntoView();
  }
  return (
    <>
      <Masthead section="apex">
        <form action={leaveLab}>
          <button className="lockLab">Lock lab</button>
        </form>
        <a href="/#disagreements" className="axLink">
          Disagreements <span aria-hidden="true">↗</span>
        </a>
      </Masthead>
      <main className="apex">
        <section className="axHero">
          <div>
            <span>Decision lab</span>
            <h1>THE APEX</h1>
            {base && (
              <p>
                {num(base.n)} decisions · {lab.summary.filter((r) => r.phase === 'archive').length}{' '}
                configurations
              </p>
            )}
            <a className="axMobileLink" href="/#disagreements">
              Disagreements ↗
            </a>
          </div>
        </section>
        {base ? (
          <>
            <div id="labTabs">
              {['Experiments', 'Reliability', 'Alerts', 'Blind review'].map((k) => (
                <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>
                  {k}
                  {k === 'Alerts' && !!pending && <b>{pending}</b>}
                </button>
              ))}
            </div>
            {tab === 'Experiments' ? (
              <Experiment {...{ lab, mask, setMask, phase, setPhase, refresh, filter, setFilter }} />
            ) : tab === 'Reliability' ? (
              <Reliability {...{ lab, inspect }} />
            ) : tab === 'Alerts' ? (
              <Queue {...{ lab, refresh, inspect }} />
            ) : (
              <Blind {...{ lab, refresh }} />
            )}
            <footer>
              Archive through {lab.latest} · Snapshot {lab.release.slice(0, 10)} · Local review only
            </footer>
          </>
        ) : (
          <section className="axPanel" role="status">
            {error || 'Opening lab cache…'}
          </section>
        )}
      </main>
    </>
  );
}
