'use client';
import { useEffect, useRef, useState } from 'react';
import '../app/archive.css';
import DeepDive from './DeepDive';
import { divisions, kinds } from '../lib/ui';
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
export function Modal({ title, close, children, wide }) {
  const ref = useRef();
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    d.querySelector('input')?.focus();
    return () => d.close();
  }, []);
  return (
    <dialog
      className={wide ? 'insights' : undefined}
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
export function Archive({ filter, setFilter, arenaRoute }) {
  const { data, error } = useData(new URLSearchParams(filter).toString(), filter.q ? 160 : 0);
  const change = (delta) => setFilter((before) => ({ ...before, offset: 0, ...delta }));
  const { kind, q, division, offset } = filter;
  return (
    <section className="fightLibrary" aria-labelledby="libraryTitle">
      <a className="arenaReturn" href={'#' + arenaRoute}>
        ← Back to arena
      </a>
      <div className="libraryHead">
        <h1 id="libraryTitle">Fight archive</h1>
        <div className="filters">
          <input
            type="search"
            aria-label="Search fights"
            placeholder="Fighter, matchup or event"
            value={q}
            maxLength={90}
            onChange={(e) => change({ q: e.target.value.replaceAll('’', "'") })}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.nativeEvent.isComposing && data?.items.length === 1)
                window.location.hash = 'fight/' + data.items[0].id;
            }}
          />
          <Division value={division} onChange={(division) => change({ division })} />
        </div>
      </div>
      <div className="archiveSheet">
        <Tabs labels={kinds} active={kind} onChange={(kind) => change({ kind })} />
        {kind === 'disagreement' && (
          <p className="note">
            Our score and the official result differ. Choose a fight to compare them round by round.
          </p>
        )}
        {q || division ? (
          <button className="clear" onClick={() => change({ q: '', division: '' })}>
            Clear filters
          </button>
        ) : null}
        {!data ? (
          <p className="note">{error || 'Searching local fights…'}</p>
        ) : (
          <>
            <div className="pager" aria-live="polite">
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
              <button
                disabled={offset + 10 >= data.total}
                onClick={() => change({ offset: offset + 10 })}
              >
                Next →
              </button>
            </div>
            {!data.total && (
              <p className="note">
                No matches in {kinds[kind].toLowerCase()}. Try a different category or clear your
                filters.
              </p>
            )}
            {data.items.length > 0 && (
              <div className="archiveColumns" aria-hidden="true">
                <span>Date</span>
                <span>Matchup / Event</span>
                <span>Division</span>
                <span>Method</span>
              </div>
            )}
            {data.items.map((f) => (
              <a key={f.id} className="item" href={'#fight/' + f.id}>
                <time dateTime={f.date}>{f.date}</time>
                <span>
                  <b>
                    <span className="redName">{f.red}</span> <i>vs</i>{' '}
                    <span className="blueName">{f.blue}</span>
                  </b>
                  <small>
                    <span className="mobileDate">{f.date} · </span>
                    {f.event}
                    <span className="mobileDate"> · {f.division}</span>
                  </small>
                </span>
                <span className="boutDivision">{f.division}</span>
                <span className="boutMethod">{f.method.replace('Decision - ', 'Decision · ')}</span>
                <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                  <path d="M3 1v14l12-7z" />
                </svg>
              </a>
            ))}
          </>
        )}
      </div>
    </section>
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
                {v ?? '‒'}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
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
export function Details({ fight }) {
  return (
    <DeepDive fight={fight}>
      {!!fight.decision && <Judges fight={fight} names={fight.sides.map((s) => s.name)} />}
    </DeepDive>
  );
}
export function Rankings({ year, setYear, division, setDivision, onSelect }) {
  const { data, error } = useData('year=' + year);
  const latest = data?.latestYear || (year === 'latest' ? null : Number(year));
  return (
    <section className="rankings">
      <div className="heading">
        <h1>Elo rankings</h1>
        <div className="filters">
          <select value={year} onChange={(e) => setYear(e.target.value)} aria-label="Year">
            <option value="latest">Latest</option>
            {Array.from({ length: latest ? latest - 2011 : 0 }, (_, i) => (
              <option key={i}>{latest - i}</option>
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
            Top 15 through {data.through}. Elo tracks results and opponent strength. Includes retired
            fighters with at least three rated fights. Select a name for their fights.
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
                      <button key={r.rank} onClick={() => onSelect(r.name)} title="Find archived fights">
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
      <h3>Find a fight</h3>
      <p>
        Search for a name, an event or a matchup like Yan vs O’Malley. Leave the box empty to browse all
        replays. Use the arrows to change the featured fight.
      </p>
      <h3>Compare the results</h3>
      <p>
        Play the arcade replay or open Fight stats. For decisions, we score each round out of 100.
        Whoever wins more rounds gets our pick. A tied count means a draw.
      </p>
      <p>
        The characters illustrate the result, not the moves in the real fight. Knockouts and submissions
        show the official winner.
      </p>
      <h3>Read the scorecard</h3>
      <p>
        Choose a round to compare strikes and grappling. Open Judges for available scorecards. In Fight
        archive, choose Disagreements to see where our result differs from the official one.
      </p>
    </div>
  );
}
