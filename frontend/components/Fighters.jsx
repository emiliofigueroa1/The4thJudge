'use client';
import { useState } from 'react';
import { useData } from './Panels';
import { clock } from '../lib/analytics.mjs';
import { Icon } from './Masthead';
import { flag, divisions } from '../lib/ui';
import '../app/fighters.css';

const methods = { knockout: 'KO/TKO', submission: 'Submission', decision: 'Decision', other: 'Other' };
const results = { W: 'Win', L: 'Loss', D: 'Draw', NC: 'No contest' };

function Record({ record: r }) {
  return (
    <span className="archiveRecord">
      {r.W}–{r.L}–{r.D}
      {r.NC > 0 && <small> · {r.NC} NC</small>}
    </span>
  );
}

function Form({ form }) {
  return (
    <span
      className="recentForm"
      role="img"
      title="Most recent first"
      aria-label={'Newest first: ' + form.map((result) => results[result]).join(', ')}
    >
      {form.map((result, i) => (
        <span key={i} data-result={result} title={results[result]}>
          {result}
        </span>
      ))}
    </span>
  );
}

function WinMix({ fighter, detail = false }) {
  const { wins, record } = fighter;
  const parts = Object.entries(methods).filter(([key]) => key !== 'other' || wins.other);
  if (!record.W) return <span className="noWins">No wins in archive</span>;
  return (
    <div className="winMix">
      <div
        className="mixTrack"
        role="img"
        aria-label={parts.map(([key, label]) => label + ' ' + wins[key]).join(', ')}
      >
        {parts.map(
          ([key, label]) =>
            wins[key] > 0 && (
              <span
                key={key}
                data-method={key}
                title={label + ' · ' + wins[key]}
                style={{ flexGrow: wins[key] }}
              />
            ),
        )}
      </div>
      {detail && (
        <div className="mixLegend">
          {parts.map(([key, label]) => (
            <span key={key}>
              <i data-method={key} />
              {label} <strong>{wins[key]}</strong>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export function Fighters({ filters, change }) {
  const { q, division, offset } = filters;
  const query = new URLSearchParams({ directory: '1', q, division, offset });
  const { data, error } = useData(query.toString(), q ? 150 : 0);
  const update = (values) => change({ ...filters, offset: 0, ...values });
  const last = data && Math.min(data.total, data.offset + data.limit);
  function page(next) {
    update({ offset: next });
    window.scrollTo(0, 0);
  }
  return (
    <section className="fighterDirectory">
      <div className="rosterHead">
        <div>
          <span className="fileLabel">UFC archive</span>
          <h1>Fighters</h1>
        </div>
        <div className="rosterFilters">
          <label>
            <svg
              viewBox="0 0 16 16"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden="true"
            >
              <circle cx="6.5" cy="6.5" r="4.8" />
              <path d="M10 10l5 5" />
            </svg>
            <input
              type="search"
              aria-label="Find a fighter"
              placeholder="Search name or nickname"
              value={q}
              maxLength={60}
              onChange={(e) => update({ q: e.target.value })}
            />
          </label>
          <select
            aria-label="Filter by division"
            value={division}
            onChange={(e) => update({ division: e.target.value })}
          >
            <option value="">All divisions</option>
            {[...divisions, 'Other'].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </div>
      </div>
      <div className="directorySheet">
        <div className="rosterCaption">
          <span role="status">
            {data
              ? data.total.toLocaleString('en-US') + ' ' + (data.total === 1 ? 'fighter' : 'fighters')
              : error || 'Finding fighters…'}
          </span>
          <div className="mixLegend">
            {Object.entries(methods).map(([key, label]) => (
              <span key={key}>
                <i data-method={key} />
                {label}
              </span>
            ))}
          </div>
          <span>
            {division ? 'Fought at ' + division + ' · All career stats' : 'Most appearances first'}
          </span>
        </div>
        {data?.items.length ? (
          <>
            <div className="rosterTable">
              <div className="rosterRow rosterLabels" aria-hidden="true">
                <span>Fighter</span>
                <span>Fights</span>
                <span>W–L–D</span>
                <span>Last 5 · newest first</span>
                <span>Wins by method</span>
              </div>
              {data.items.map((f) => (
                <a key={f.id} className="rosterRow" href={'#fighter/' + f.id}>
                  <span className="rosterName">
                    <strong>{f.name}</strong>
                    <small>
                      {f.primary}
                      {f.nickname && ' · “' + f.nickname + '”'}
                    </small>
                  </span>
                  <span className="appearances">{f.appearances}</span>
                  <Record record={f.record} />
                  <Form form={f.form} />
                  <WinMix fighter={f} />
                  <Icon name="forward" />
                </a>
              ))}
            </div>
            <div className="directoryPager">
              <button
                disabled={!offset}
                aria-label="Previous page"
                onClick={() => page(Math.max(0, offset - data.limit))}
              >
                ← Previous
              </button>
              <span>
                {offset + 1}–{last} of {data.total.toLocaleString('en-US')}
              </span>
              <button disabled={last >= data.total} aria-label="Next page" onClick={() => page(last)}>
                Next →
              </button>
            </div>
          </>
        ) : (
          data && (
            <div className="emptyDirectory">
              <p>No matching fighters.</p>
              <button onClick={() => update({ q: '', division: '' })}>Clear filters</button>
            </div>
          )
        )}
      </div>
      <div className="directoryFoot">
        <span>Records include all divisions. The last five results are shown newest first.</span>
      </div>
    </section>
  );
}

function CareerAverages({ stats }) {
  if (!stats?.bouts) return null;
  const rate = (value) => (Number.isFinite(value) ? value.toFixed(2) : '—');
  const accuracy = stats.significant_accuracy;
  const control = stats.control_per_15;
  const measures = [
    ['Significant strikes landed', rate(stats.significant_landed_per_minute), 'per minute'],
    [
      'Strike accuracy',
      Number.isFinite(accuracy) ? Math.round(100 * accuracy) + '%' : '—',
      'of significant attempts',
      accuracy,
    ],
    ['Takedowns landed', rate(stats.takedowns_per_15), 'per 15 minutes'],
    [
      'Control time',
      Number.isFinite(control) ? clock(Math.round(control)) : '—',
      'per 15 minutes',
      Number.isFinite(control) ? control / 900 : null,
    ],
  ];
  return (
    <section className="careerRates" aria-label="Career averages">
      <h2>
        Career averages{' '}
        <span>
          All divisions · {stats.bouts} {stats.bouts === 1 ? 'fight' : 'fights'}
        </span>
      </h2>
      <dl>
        {measures.map(([label, amount, unit, share]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>
              <strong>{amount}</strong>
              {Number.isFinite(share) && (
                <span className="rateTrack" aria-hidden="true">
                  <i style={{ width: 100 * share + '%' }} />
                </span>
              )}
              <small>{unit}</small>
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Bout({ fight: e }) {
  const play = /^(Decision|KO\/TKO|TKO - Doctor|Submission)/.test(e.method);
  const Tag = play ? 'a' : 'div';
  return (
    <Tag className="fightLine" href={play ? '#fight/' + e.id : undefined}>
      <b data-result={e.result} title={results[e.result]}>
        {e.result}
      </b>
      <span>
        <strong>{e.opponent}</strong>
        <small>{e.event}</small>
      </span>
      <span>
        {e.method}
        <small>
          {e.division} · {e.date}
        </small>
      </span>
      {play && <Icon name="play" />}
    </Tag>
  );
}
export function Profile({ id }) {
  const { data: f, error } = useData('profile=' + encodeURIComponent(id));
  const [division, setDivision] = useState('');
  const divisionsFought = [...new Set(f?.events.map((e) => e.division))];
  const events = f?.events.filter((e) => !division || e.division === division);
  const pools = f?.pools.filter((p) => p.division !== 'Other');
  return (
    <section className="careerFile">
      <a className="backToRoster" href="#fighters">
        ← Fighters
      </a>
      {!f ? (
        <p role="status">{error || 'Loading profile…'}</p>
      ) : (
        <>
          <div className="careerHead">
            <div>
              <span className="fileLabel">
                {flag(f.code)} {[f.country, f.primary].filter(Boolean).join(' · ') || 'Fighter profile'}
              </span>
              <h1 className="bioName">{f.name}</h1>
              {f.nickname && <p className="alias">“{f.nickname}”</p>}
              <div className="facts">
                {[f.height && 'Height ' + f.height, f.reach && 'Reach ' + f.reach, f.stance]
                  .filter(Boolean)
                  .join(' · ')}
              </div>
              {f.photoSource && (
                <a className="ufcSource" href={f.photoSource} target="_blank" rel="noreferrer">
                  UFC {f.photoSource.includes('/athlete/') ? 'athlete' : 'event'} page ↗
                </a>
              )}
            </div>
            <div className="careerRecord">
              <span className="fileLabel">Archive record · W–L–D</span>
              <Record record={f.record} />
              <span>
                {f.events.length} {f.events.length === 1 ? 'fight' : 'fights'} ·{' '}
                {f.events.at(-1)?.date.slice(0, 4)}
                {f.events[0]?.date.slice(0, 4) !== f.events.at(-1)?.date.slice(0, 4) &&
                  '–' + f.events[0].date.slice(0, 4)}
              </span>
            </div>
          </div>
          <CareerAverages stats={f.averages} />
          <div className="careerSummary">
            <div>
              <h2>Wins by method</h2>
              <WinMix fighter={f} detail />
            </div>
            <div>
              <h2>Recent form</h2>
              <Form form={f.form} />
              <small>Newest first</small>
            </div>
          </div>
          {pools.length > 0 && (
            <div className="eloStrip">
              {pools.map((p) => (
                <div key={p.division}>
                  <small>{p.division === 'ALL' ? 'Overall' : p.division}</small>
                  <strong>{Math.round(p.rating)} Elo</strong>{' '}
                  <span>{p.rank ? '#' + p.rank : 'Unranked'}</span>
                </div>
              ))}
            </div>
          )}
          <div className="historyHead">
            <h2>
              Fight history <span>{events.length}</span>
            </h2>
            {divisionsFought.length > 1 && (
              <select
                aria-label="Filter fight history"
                value={division}
                onChange={(e) => setDivision(e.target.value)}
              >
                <option value="">All divisions</option>
                {divisionsFought.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </select>
            )}
          </div>
          <div className="fightLog">
            {events.map((e) => (
              <Bout key={e.id} fight={e} />
            ))}
          </div>
        </>
      )}
    </section>
  );
}
