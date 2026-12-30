'use client';
import Interactions from './Interactions';
import { useState } from 'react';
import { agreement, result, technique, flag } from '../lib/ui';
import {
  factors,
  targets,
  positions,
  measures,
  clock,
  accuracy,
  values,
  scores,
  biggestGap,
  strikeRounds,
} from '../lib/analytics.mjs';

const number = (v) => (v == null ? '‒' : v.toFixed(2));
function Profile({ fighter: s, winner, model }) {
  return (
    <div className={'bio side' + s.side}>
      <div>
        <small>
          {winner === s.side ? (
            <b>
              <svg aria-hidden="true" viewBox="0 0 12 10" fill="currentColor">
                <path d="M0 1h2v2h2V1h1V0h2v1h1v2h2V1h2v6H0zm0 7h12v2H0z" />
              </svg>{' '}
              {model ? 'Our' : 'Official'} winner
            </b>
          ) : s.side === 1 ? (
            'Red corner'
          ) : (
            'Blue corner'
          )}
        </small>
        <h3>
          <a href={'#fighter/' + s.id}>{s.name}</a>
        </h3>
        <span title="UFC record through this event">
          {flag(s.code)} UFC {[s.w, s.l, s.d].join('–')}
          {s.nc ? ' · ' + s.nc + ' NC' : ''}
        </span>
      </div>
    </div>
  );
}
function Scoreboard({ f }) {
  const model = !!f.decision,
    v = f.verdict;
  const profile = (i) => (
    <Profile fighter={f.sides[i]} model={model} winner={model ? v.winner_side : f.official} />
  );
  return (
    <>
      <div className="scoreboard">
        {profile(0)}
        <div className="scoreline">
          <small>{model ? (v.winner_side ? 'Our rounds' : 'Our draw') : 'Finish'}</small>
          {model ? (
            <strong>
              <span className="side1">{v.rounds_a}</span> – <span className="side2">{v.rounds_b}</span>
            </strong>
          ) : (
            <strong>{f.kind === 'submission' ? 'SUB' : 'KO/TKO'}</strong>
          )}
          {model ? (
            !!v.ties && <span>{v.ties} tied</span>
          ) : (
            <span>
              R{f.end_round} · {f.end_time}
            </span>
          )}
        </div>
        {profile(1)}
      </div>
      <div className="ruling">
        {model ? (
          <>
            <b className={agreement(f) ? 'matchYes' : 'matchNo'}>
              {agreement(f) ? 'Agrees' : 'Disagrees'} with official decision
            </b>
            <span>
              Official · {result(f)} · {f.method}
            </span>
          </>
        ) : (
          <b>
            {result(f)} · {technique(f)}
          </b>
        )}
      </div>
    </>
  );
}

function RoundStrip({ f, n, select }) {
  return (
    <section className="roundStrip" aria-label="Round filter">
      <button aria-pressed={n === 0} onClick={() => select(0)}>
        Full fight
      </button>
      {Array.from({ length: f.end_round }, (_, i) => {
        const r = i + 1,
          [a, b] = scores(f, r);
        return (
          <button key={r} aria-label={'Round ' + r} aria-pressed={n === r} onClick={() => select(r)}>
            <b>R{r}</b>
            {f.decision ? (
              <span>
                <strong className="side1">{number(a)}</strong>{' '}
                <strong className="side2">{number(b)}</strong>
              </span>
            ) : (
              <span>{clock(f.rounds.find((row) => row.round_no === r)?.seconds)}</span>
            )}
          </button>
        );
      })}
    </section>
  );
}

function RoundStrikes({ fight }) {
  return (
    <div className="strikeRounds">
      <div className="strikeKey">
        {fight.sides.map((s) => (
          <span key={s.side} className={'side' + s.side}>
            {s.name}
          </span>
        ))}
      </div>
      {strikeRounds(fight).map(([red, blue], i) => (
        <div key={i} className="strikeRound">
          <b className="side1">{red.count ?? '—'}</b>
          <span aria-hidden="true">
            <i style={{ width: red.percent + '%' }} />
          </span>
          <strong>R{i + 1}</strong>
          <span aria-hidden="true">
            <i style={{ width: blue.percent + '%' }} />
          </span>
          <b className="side2">{blue.count ?? '—'}</b>
        </div>
      ))}
    </div>
  );
}

function StrikeMap({ fight, n, pair, view, setView }) {
  const full = !n && fight.end_round > 1;
  const labels = full ? ['Rounds', 'Target', 'Position'] : ['Target', 'Position'];
  const active = labels.includes(view) ? view : 'Target';
  const groups = active === 'Position' ? positions : targets;
  const paths = Object.keys(groups);
  const totals = pair.map((x) => x.significant_landed);
  return (
    <section className="insightCard">
      <div className="cap">
        <h3>Strike map</h3>
        <div className="switcher">
          {labels.map((label) => (
            <button key={label} aria-pressed={active === label} onClick={() => setView(label)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <p>Significant strikes landed</p>
      {active === 'Rounds' ? (
        <RoundStrikes fight={fight} />
      ) : (
        <div className="network">
          <svg aria-hidden="true" viewBox="0 0 400 180" preserveAspectRatio="none">
            {pair.map((row, i) =>
              paths.map((key, j) => {
                const v = row[key + '_landed'];
                return (
                  <path
                    key={i + key}
                    transform={i ? 'translate(400 0) scale(-1 1)' : undefined}
                    d={'M35 90 C92 90 69 ' + (30 + 60 * j) + ' 137 ' + (30 + 60 * j)}
                    fill="none"
                    stroke={i ? 'var(--azure)' : 'var(--coral)'}
                    opacity={v ? 0.75 : 0.2}
                    strokeWidth={v && totals[i] ? 2 + (12 * v) / totals[i] : 1}
                    strokeDasharray={v ? undefined : '4 4'}
                  />
                );
              }),
            )}
          </svg>
          <strong className="node side1">{totals[0] ?? '‒'}</strong>
          <div>
            {paths.map((k) => (
              <div className="branch" key={k}>
                <b className="side1">{pair[0][k + '_landed'] ?? '‒'}</b>
                {groups[k]}
                <b className="side2">{pair[1][k + '_landed'] ?? '‒'}</b>
              </div>
            ))}
          </div>
          <strong className="node side2">{totals[1] ?? '‒'}</strong>
        </div>
      )}
      <div className="accuracy">
        {pair.map((row, i) => (
          <strong key={i} className={'side' + (i + 1)}>
            {accuracy(row.significant_landed, row.significant_attempted)}
          </strong>
        ))}
        <span>Strike accuracy</span>
      </div>
      <p>
        {active === 'Rounds'
          ? 'Each bar shows strikes landed in that round. A dash means the count is unavailable.'
          : 'Target and position show the same strikes from two angles. Line width shows each group’s share.'}
      </p>
    </section>
  );
}
function Bars({ pair, points }) {
  // Points share one unit. Counts and durations use a separate scale per row.
  const high = points
    ? Math.max(0, ...pair.flatMap((row) => Object.values(row.earned).filter(Number.isFinite)))
    : null;
  return (
    <div className="measures">
      {Object.entries(factors).map(([key, label]) => {
        const raw = pair.map((row) => row[key]),
          amount = points ? pair.map((row) => row.earned?.[key]) : raw;
        const max = high ?? Math.max(0, ...amount.map((x) => x ?? 0));
        const show = (i) =>
          points ? number(amount[i]) : key === 'control_seconds' ? clock(raw[i]) : (raw[i] ?? '‒');
        return (
          <div key={key}>
            <div>
              <b className="side1">{show(0)}</b>
              <span>{label}</span>
              <b className="side2">{show(1)}</b>
            </div>
            <div className="balance" aria-hidden="true">
              {amount.map((v, i) => (
                <div key={i}>
                  <i
                    style={{
                      width: amount.every(Number.isFinite) && max ? (100 * v) / max + '%' : '0%',
                    }}
                  />
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
function Overview({ f, n, pair, strikeView, setStrikeView, preferPoints, setPreferPoints }) {
  const hasPoints = !!(n && f.decision && pair.every((r) => r.earned && Object.keys(r.earned).length));
  const points = hasPoints && preferPoints;
  const edge = hasPoints && biggestGap(pair);
  const [red, blue] = scores(f, n);
  const roundLead =
    red == null || blue == null
      ? null
      : Math.abs(red - blue) < 1e-9
        ? 'Tied round'
        : 'Round leader · ' +
          f.sides[red > blue ? 0 : 1].name +
          ' by ' +
          number(Math.abs(red - blue)) +
          ' pts';
  return (
    <div className="overview">
      <section className="insightCard">
        <div className="cap">
          <h3>{n ? 'Round ' + n : 'Fight'} breakdown</h3>
          {hasPoints && (
            <div className="switcher">
              <button aria-pressed={points} onClick={() => setPreferPoints(true)}>
                Points
              </button>
              <button aria-pressed={!points} onClick={() => setPreferPoints(false)}>
                Stats
              </button>
            </div>
          )}
        </div>
        <p>
          {roundLead && (
            <strong className={red === blue ? '' : red > blue ? 'side1' : 'side2'}>
              {roundLead} ·{' '}
            </strong>
          )}
          {points
            ? 'Points earned'
            : n
              ? 'Recorded actions this round'
              : 'Recorded actions across all rounds'}
        </p>
        <Bars pair={pair} points={points} />
        {edge ? (
          <p className="gap">
            Largest category gap ·{' '}
            <strong className={'side' + edge.side}>
              {f.sides[edge.side - 1].name} +{number(edge.gap)}
            </strong>{' '}
            in {edge.label.toLowerCase()}
          </p>
        ) : (
          <p>
            {!f.decision
              ? 'Finishes use the official result. The model scores decisions only.'
              : n
                ? 'Other strikes are total strikes minus significant strikes.'
                : 'Select a round to compare the two fighters. Whoever wins more rounds gets our pick.'}
          </p>
        )}
      </section>
      <StrikeMap fight={f} n={n} pair={pair} view={strikeView} setView={setStrikeView} />
    </div>
  );
}
function Sheet({ pair, f, n }) {
  return (
    <section className="insightCard sheet">
      <h3>{n ? 'Round ' + n : 'Full fight'} statistics</h3>
      <p>
        Each cell shows landed / attempted and accuracy. Attempts earn no model points. A dash means
        unavailable or undefined.
      </p>
      <table>
        <thead>
          <tr>
            <th>Measure</th>
            {f.sides.map((s) => (
              <th key={s.side} className={'side' + s.side}>
                {s.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Object.entries(measures).map(([key, label]) => (
            <tr key={key}>
              <td>{label}</td>
              {pair.map((row, i) => {
                const a = row[key + '_landed'],
                  b = row[key + '_attempted'];
                return (
                  <td key={i}>
                    {a ?? '‒'} / {b ?? '‒'} <small>{accuracy(a, b)}</small>
                  </td>
                );
              })}
            </tr>
          ))}
          {['other_landed', 'knockdowns', 'control_seconds', 'reversals', 'submission_attempts'].map(
            (k) => (
              <tr key={k}>
                <td>{factors[k] || 'Submission attempts'}</td>
                {pair.map((row, i) => (
                  <td key={i}>{k === 'control_seconds' ? clock(row[k]) : (row[k] ?? '‒')}</td>
                ))}
              </tr>
            ),
          )}
        </tbody>
      </table>
      <p>
        Other strikes = total strikes − significant strikes. Head, body and legs describe targets.
        Distance, clinch and ground describe positions.
      </p>
    </section>
  );
}
export default function DeepDive({ fight: f, children }) {
  const [n, select] = useState(0),
    [tab, setTab] = useState('Overview'),
    [strikeView, setStrikeView] = useState('Rounds'),
    [preferPoints, setPreferPoints] = useState(true);
  const pair = values(f, n);
  return (
    <div className="dive">
      <Scoreboard f={f} />
      <div className="diveNav">
        {[
          'Overview',
          ...(f.analysis ? ['Interactions'] : []),
          'All stats',
          ...(f.decision ? ['Judges'] : []),
        ].map((k) => (
          <button key={k} aria-pressed={k === tab} onClick={() => setTab(k)}>
            {k}
          </button>
        ))}
      </div>
      {tab === 'Judges' ? (
        <section className="insightCard">
          <h3>Official scorecards</h3>
          {children}
        </section>
      ) : (
        <>
          <RoundStrip {...{ f, n, select }} />
          <p className="scaleNote">
            {f.decision
              ? 'Our scores are out of 100. Select a round to see its stats.'
              : 'Round durations · Select a round to filter the statistics.'}
          </p>
          {tab === 'Interactions' ? (
            <Interactions f={f} n={n} select={select} />
          ) : tab === 'Overview' ? (
            <Overview {...{ f, n, pair, strikeView, setStrikeView, preferPoints, setPreferPoints }} />
          ) : (
            <Sheet {...{ pair, f, n }} />
          )}
        </>
      )}
      <footer>
        <b>{f.event}</b> · {f.date} · {f.division} · R{f.end_round} {f.end_time}
        {f.referee ? ' · Referee ' + f.referee : ''}
      </footer>
    </div>
  );
}
