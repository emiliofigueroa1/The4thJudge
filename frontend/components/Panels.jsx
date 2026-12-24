'use client';
import { useEffect, useRef, useState } from 'react';
import { agreement, divisions, kinds, result, tally, technique } from '../lib/ui';
export function useData(query, delay = 0) {
  const [state, update] = useState({});
  useEffect(() => {
    const abort = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const response = await fetch('/api/archive?' + query, {
          signal: abort.signal,
          cache: 'no-store',
        });
        const data = await response.json();
        if (!response.ok) throw Error(data.message || 'Cannot read archive.');
        update({ data, query });
      } catch (e) {
        if (!abort.signal.aborted) update({ query, error: e.message });
      }
    }, delay);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [query, delay]);
  return state.query === query ? state : {};
}
export function Modal({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    d.querySelector('input')?.focus();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="panelTitle"
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="inner">
        <div className="bar">
          <h2 id="panelTitle">{title}</h2>
          <button onClick={close} aria-label="Close">
            ×
          </button>
        </div>
        <div className="content">{children}</div>
      </div>
    </dialog>
  );
}
function Tabs({ labels, active, onChange }) {
  return (
    <div className="tabs">
      {Object.entries(labels).map(([key, text]) => (
        <button key={key} aria-pressed={key === active} onClick={() => onChange(key)}>
          {text}
        </button>
      ))}
    </div>
  );
}
function Division({ value, onChange, ranking = false }) {
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label="Division">
      <option value="">All divisions</option>
      {ranking && <option value="ALL">Overall</option>}
      {divisions.map((d) => (
        <option key={d}>{d}</option>
      ))}
      {!ranking && <option>Other</option>}
    </select>
  );
}
export function Archive({ filter, setFilter, select }) {
  const { data, error } = useData(new URLSearchParams(filter).toString(), filter.q ? 160 : 0);
  const change = (delta) => setFilter((before) => ({ ...before, offset: 0, ...delta }));
  const { kind, q, division, offset } = filter;
  return (
    <>
      <Tabs labels={kinds} active={kind} onChange={(kind) => change({ kind })} />
      <div className="filters">
        <input
          type="search"
          aria-label="Search fights"
          placeholder="Name, event or Yan vs O’Malley"
          value={q}
          maxLength={90}
          onChange={(e) => change({ q: e.target.value.replaceAll('’', "'") })}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && data?.items.length === 1) select(data.items[0].id);
          }}
        />
        <Division value={division} onChange={(division) => change({ division })} />
      </div>
      {q || division ? (
        <button className="clear" onClick={() => change({ q: '', division: '' })}>
          Clear filters
        </button>
      ) : null}
      {!data ? (
        <p className="note">{error || 'Searching local fights…'}</p>
      ) : (
        <>
          <div className="pager">
            <button disabled={!offset} onClick={() => change({ offset: offset - 10 })}>
              ← Prev
            </button>
            <span>
              {data.total
                ? offset +
                  1 +
                  '–' +
                  (offset + data.items.length) +
                  ' of ' +
                  data.total.toLocaleString('en-US')
                : '0 fights'}
            </span>
            <button disabled={offset + 10 >= data.total} onClick={() => change({ offset: offset + 10 })}>
              Next →
            </button>
          </div>
          {!data.total && (
            <p className="note">
              No matches in {kinds[kind].toLowerCase()}. Try a different category or clear your filters.
            </p>
          )}
          {data.items.map((f) => (
            <button key={f.id} className="item" onClick={() => select(f.id)}>
              <span>
                <b>
                  {f.red} <i>vs</i> {f.blue}
                </b>
                <small>
                  {f.date} · {f.event} · {f.division}
                </small>
              </span>
              <strong>›</strong>
            </button>
          ))}
        </>
      )}
    </>
  );
}
function Table({ heads, rows, mark = false }) {
  return (
    <table>
      <thead>
        <tr>
          {heads.map((h, i) => (
            <th key={i}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, j) => (
          <tr key={j}>
            {row.map((v, i) => (
              <td key={i} className={i && mark && Number(v) > Number(row[3 - i]) ? 'better' : ''}>
                {v ?? '—'}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
const categories = {
  significant_landed: 'Significant strikes',
  other_landed: 'Other strikes',
  knockdowns: 'Knockdowns',
  takedowns_landed: 'Takedowns landed',
  control_seconds: 'Control (s)',
  reversals: 'Reversals',
};
const targets = { head_landed: 'Head', body_landed: 'Body', leg_landed: 'Legs' };
const positions = { distance_landed: 'Distance', clinch_landed: 'Clinch', ground_landed: 'Ground' };

function RoundStats({ fight: f }) {
  const [number, setNumber] = useState(1);
  const pair = [1, 2].map((side) => f.rounds.find((r) => r.round_no === number && r.side === side));
  const names = f.sides.map((s) => s.name);
  const scored = pair.every((r) => r?.earned);
  const raw = (fields) =>
    Object.entries(fields).map(([key, label]) => [label, ...pair.map((r) => r?.[key])]);
  const rows = Object.entries(categories).map(([key, label]) => [
    label,
    ...pair.map((r, i) => {
      const value =
        key === 'other_landed'
          ? r?.total_landed == null || r.significant_landed == null
            ? null
            : r.total_landed - r.significant_landed
          : r?.[key];
      const points = r?.earned?.[key];
      return (
        <span key={i}>
          {value ?? '—'}
          {scored && (
            <small className="earned">{points == null ? 'Excluded' : points.toFixed(2) + ' pts'}</small>
          )}
        </span>
      );
    }),
  ]);
  if (scored)
    rows.push([
      'Round score',
      ...[1, 2].map((side) =>
        f.scores.find((r) => r.round_no === number && r.side === side)?.score?.toFixed(2),
      ),
    ]);
  return (
    <>
      <div className="rounds">
        {Array.from({ length: f.end_round }, (_, i) => (
          <button key={i} onClick={() => setNumber(i + 1)} aria-pressed={number === i + 1}>
            R{i + 1}
          </button>
        ))}
      </div>
      {scored && (
        <p className="note">
          Gold shows points earned. Each additional action earns a little less. Totals use unrounded
          points.
        </p>
      )}
      <Table heads={['Recorded', ...names]} rows={rows} />
      <p className="note">
        Other strikes = total strikes minus significant strikes. A dash means the measurement is missing.
      </p>
      <h3 className="strike-title">Strike breakdown</h3>
      <Table
        heads={['Landed', ...names]}
        rows={raw({ total_landed: 'Total strikes', significant_landed: 'Significant strikes' })}
      />
      <p className="note">
        Target and position describe the same significant strikes.
        {scored ? ' Each landed strike earns credit once.' : ''}
      </p>
      <Table heads={['By target', ...names]} rows={raw(targets)} />
      <Table heads={['By position', ...names]} rows={raw(positions)} />
    </>
  );
}
function Judges({ fight: f, names }) {
  const labels = {
    sheet_reviewed: 'Checked against the original UFC scorecard.',
    compared: 'Panel checked against recorded totals.',
    review: 'Some judge assignments or scores are under review.',
    totals_only: 'Only totals are available.',
    single_source: 'One source available.',
  };
  return (
    <>
      <p className="note">{labels[f.evidence.status] || 'No verified scorecards available.'}</p>
      {!f.judges.length && f.evidence.status === 'review' && (
        <p className="note">No judge totals are available for this fight.</p>
      )}
      {f.judges.length > 0 && (
        <Table
          heads={['Judge', ...names]}
          rows={f.judges.map((j) => [j.judge || 'Unnamed', j.first_total, j.second_total])}
          mark
        />
      )}
      {f.judges.map((j, i) => {
        const rounds = f.judgeRounds.filter((r) => r.judge === j.judge);
        return rounds.length ? (
          <details key={i}>
            <summary>{j.judge}</summary>
            <Table
              heads={['Round', ...names]}
              rows={rounds.map((r) => ['R' + r.round_no, r.first, r.second])}
              mark
            />
          </details>
        ) : null;
      })}
      {Object.entries(f.evidence.links)
        .filter(([, url]) => /^https:\/\/(www\.)?(ufc\.com|mmadecisions\.com)\//.test(url))
        .map(([key, url]) => (
          <a key={key} className="source" href={url} target="_blank" rel="noreferrer">
            {{ sheet: 'Original sheet', article: 'UFC scorecards', mma: 'MMA Decisions' }[key] || key} ↗
          </a>
        ))}
    </>
  );
}
export function Details({ fight: f }) {
  const [active, setActive] = useState(f.decision ? 'model' : 'finish'),
    names = f.sides.map((s) => s.name);
  const rounds = Array.from({ length: f.end_round }, (_, i) => [
    'R' + (i + 1),
    ...[1, 2].map((side) =>
      f.scores?.find((r) => r.side === side && r.round_no === i + 1)?.score?.toFixed(2),
    ),
  ]);
  return (
    <>
      <div className="desc">
        <h3>{names.join(' vs ')}</h3>
        <p>
          {f.event} · {f.date}
        </p>
        <p>
          {f.division} · {f.method} · R{f.end_round} {f.end_time}
        </p>
        {f.referee && <p>Referee · {f.referee}</p>}
      </div>
      <div className="summaries">
        <div>
          <small>Official result</small>
          <strong>{result(f)}</strong>
        </div>
        {f.decision ? (
          <div>
            <small>Model · {tally(f.verdict)}</small>
            <strong>{result(f, true)}</strong>
          </div>
        ) : (
          <div>
            <small>Recorded finish</small>
            <strong>{technique(f)}</strong>
          </div>
        )}
      </div>
      <Tabs
        active={active}
        labels={
          f.decision
            ? { model: 'Model', judges: 'Judges', stats: 'Round stats' }
            : { finish: 'Finish', stats: 'Round stats' }
        }
        onChange={setActive}
      />
      {active === 'model' && (
        <>
          <p className={agreement(f) ? 'agree' : 'disagree'}>
            {agreement(f) ? 'Agrees' : 'Disagrees'} with official decision
          </p>
          <Table heads={['Round', ...names]} rows={rounds} mark />
          <p className="note">
            Each fighter earns up to 100 points per round. The higher unrounded score wins that round.{' '}
            {f.rounds[0]?.earned && 'Open Round stats to see each category’s points.'}
          </p>
        </>
      )}
      {active === 'judges' && <Judges fight={f} names={names} />}
      {active === 'stats' && <RoundStats fight={f} />}
      {active === 'finish' && (
        <>
          <p className="note">
            {result(f)} won by {f.method} at {f.end_time} of round {f.end_round}.{' '}
            {f.technique
              ? 'Recorded detail · ' + f.technique + '.'
              : 'The source lists no further technique.'}
          </p>
          <p className="note">
            The replay uses the official result. The judging model only scores decisions.
          </p>
        </>
      )}
      <p className="note">
        {f.sides
          .map((s) => s.name + ' ' + [s.w, s.l, s.d].join('–') + (s.nc ? ' (' + s.nc + ' NC)' : ''))
          .join('  /  ')}{' '}
        · UFC archive records through this event date.
      </p>
    </>
  );
}
export function Rankings({ year, setYear, division, setDivision, onSelect }) {
  const { data, error } = useData('year=' + year);
  return (
    <section className="rankings">
      <div className="heading">
        <h1>Elo rankings</h1>
        <div className="filters">
          <select value={year} onChange={(e) => setYear(e.target.value)} aria-label="Year">
            {Array.from({ length: 15 }, (_, i) => (
              <option key={i}>{2026 - i}</option>
            ))}
          </select>
          <Division ranking value={division} onChange={setDivision} />
        </div>
      </div>
      {!data ? (
        <p>{error || 'Loading…'}</p>
      ) : (
        <>
          <p className="note">
            Through {data.through} · Top 15 in each pool · Three rated fights required · Includes retired
            fighters
          </p>
          <div className={'boards ' + (division ? 'single' : '')}>
            {(division ? [division] : ['ALL', ...divisions]).map((d) => {
              const rows = data.items.filter((r) => r.division === d);
              if (!rows.length && !division) return null;
              return (
                <section key={d}>
                  <h2>{d === 'ALL' ? 'Overall' : d}</h2>
                  {rows.length ? (
                    rows.map((r) => (
                      <button
                        key={r.rank}
                        onClick={() => onSelect(r.name)}
                        title="Find archived decisions"
                      >
                        <small>{r.rank}</small>
                        <span>{r.name}</span>
                        <b>{r.rating.toFixed(1)}</b>
                      </button>
                    ))
                  ) : (
                    <p className="note">No qualifying fighters yet.</p>
                  )}
                </section>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
export function Guide() {
  return (
    <div className="desc">
      <h3>Pick a fight</h3>
      <p>
        Choose Decisions, Knockouts or Submissions in Fight archive. Search for one fighter or type two
        names with “vs” between them.
      </p>
      <h3>Press Go</h3>
      <p>
        The red fox and blue wolf are fictional corner mascots. Their scuffle illustrates which corner
        won. The moves are symbolic.
      </p>
      <p>
        On decisions, the model’s winning corner celebrates. Check the banner for agreement with the
        official decision. Draws keep both mascots standing. Finishes use the recorded winner and method.
      </p>
      <h3>Fight details</h3>
      <p>
        Open the bottom panel for results, stats and available judge sheets. Use Replay to run it again
        or Escape to go back.
      </p>
      <h3>Rankings</h3>
      <p>
        Each yearly board uses the last available local Elo ratings through that year. Click a name to
        search their decisions.
      </p>
    </div>
  );
}
