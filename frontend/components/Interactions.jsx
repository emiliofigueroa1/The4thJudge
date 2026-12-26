import { factors } from '../lib/analytics.mjs';
const labels = {
  ...factors,
  head_landed: 'Head strikes',
  leg_landed: 'Leg strikes',
  body_landed: 'Body strikes',
};
const fmt = (x) => (x == null ? '‒' : x.toFixed(2));
const delta = (x) => (x == null ? '‒' : (x > 0 ? '+' : '') + fmt(x));
const units = (row, num) => (num == null ? '‒' : num + (row.factor === 'control_seconds' ? ' s' : ''));

function Summary({ f, select }) {
  return (
    <section className="insightCard interaction">
      <h3>How did the matchup change?</h3>
      <p>
        Choose a round for each fighter’s usual output, the next round and the model’s sensitivity to
        individual actions.
      </p>
      {Array.from({ length: f.end_round }, (_, i) => {
        const r = i + 1,
          rows = f.rounds.filter((x) => x.round_no === r);
        const available = f.analysis.response.filter((x) => x.round_no === r && x.n >= 3);
        const changes = f.analysis.leverage.filter((x) => x.round_no === r && x.fight_change != null);
        return (
          <button type="button" key={r} className="interactionRow" onClick={() => select(r)}>
            <span>R{r}</span>
            <div>
              <strong>
                <span className="side1">
                  {rows.find((x) => x.side === 1)?.significant_landed ?? '‒'}
                </span>{' '}
                vs{' '}
                <span className="side2">
                  {rows.find((x) => x.side === 2)?.significant_landed ?? '‒'}
                </span>{' '}
                significant strikes
              </strong>
              <p>
                {r === f.end_round
                  ? 'Final round'
                  : available.length
                    ? available.length + ' next-round comparisons'
                    : 'Too few comparable rounds'}
              </p>
            </div>
            {!!f.decision && (
              <em>
                {changes.length
                  ? 'Verdict sensitive to ' +
                    changes.length +
                    (changes.length === 1 ? ' category' : ' categories')
                  : 'No single category changes the verdict'}
              </em>
            )}
            <span aria-hidden="true">→</span>
          </button>
        );
      })}
      <p>
        Verdict sensitivity tests removing some or all of one fighter’s earned units in one category. A
        draw counts as a change. Historical comparisons describe associations only.
      </p>
    </section>
  );
}

function History({ f, n, side }) {
  const other = 3 - side;
  const ctx = f.analysis.context.find((x) => x.round_no === n && x.side === side);
  const opp = f.analysis.context.find((x) => x.round_no === n && x.side === other);
  const current = f.rounds.find((x) => x.round_no === n && x.side === side);
  const rival = f.sides[other - 1].name;
  const events = f.analysis.response.filter((x) => x.round_no === n && x.side === side);
  const flow = events[0];
  const count = current?.significant_landed;
  const next = f.rounds.find((x) => x.round_no === n + 1 && x.side === side);
  return (
    <section className="insightCard interaction">
      <h3 className={'side' + side}>{f.sides[side - 1].name}</h3>
      <p>Significant strikes landed in R{n}</p>
      <div className="historyRow">
        <div>
          <small>Actual</small>
          <strong className={'side' + side}>{count ?? '‒'}</strong>
        </div>
        <div>
          <small>Usual · {ctx?.n ?? '‒'} bouts</small>
          <strong>{fmt(ctx?.produced)}</strong>
        </div>
        <div>
          <small>Difference</small>
          <strong>{delta(ctx?.produced != null && count != null ? count - ctx.produced : null)}</strong>
        </div>
      </div>
      {ctx?.volume != null ? (
        <p>
          Attempt volume accounts for <b>{delta(ctx.volume)}</b> strikes and accuracy for{' '}
          <b>{delta(ctx.conversion)}</b> of the difference.
        </p>
      ) : (
        <p>
          {!ctx
            ? 'Requires a five-minute round in a known division.'
            : ctx.n < 3
              ? 'Too few prior rounds for a personal baseline.'
              : 'The volume and accuracy split is unavailable.'}
        </p>
      )}
      <p>
        {rival}{' '}
        {opp?.faced != null
          ? 'typically absorbed ' + fmt(opp.faced) + ' in this round across ' + opp.n + ' earlier bouts.'
          : 'has no reliable comparison here.'}
      </p>
      <h4>{next ? 'After facing ' + rival + ' in R' + n : 'End of fight'}</h4>
      {flow ? (
        <>
          <div className="flow">
            <strong>
              {flow.starting} → {flow.following}
            </strong>{' '}
            R{n} to R{n + 1} · {delta(flow.following - flow.starting)} landed
          </div>
          {events.map((row) => (
            <div key={row.exposure} className="responseRow">
              <b>
                {labels[row.exposure]} against · {row.observed}
                {row.exposure === 'control_seconds' ? ' s' : ''}
              </b>
              <p>
                {row.n} prior {row.n === 1 ? 'comparison' : 'comparisons'} with fewer than{' '}
                {row.threshold}
                {row.exposure === 'control_seconds' ? ' s' : ''}
              </p>
              {row.mean_change != null ? (
                <p>
                  Average change <b>{delta(row.mean_change)}</b> ({row.min_change} to {row.max_change}).
                  Observed change was <b>{delta(row.following - row.starting - row.mean_change)}</b> from
                  that average.
                </p>
              ) : (
                <p>Too few matches to estimate a difference.</p>
              )}
            </div>
          ))}
        </>
      ) : (
        <p>
          {!next
            ? 'No next round to measure.'
            : !ctx || next.seconds !== 300
              ? 'Requires two full five-minute rounds in a known division.'
              : 'No qualifying event with complete strike data.'}
        </p>
      )}
    </section>
  );
}

function Sensitivity({ f, n }) {
  const rows = f.analysis.leverage.filter((x) => x.round_no === n);
  return (
    <section className="insightCard interaction sensitivity">
      <h3>What would change the model’s call?</h3>
      <p>
        Subtract one unit to see the point cost. The last columns give the fewest units to remove to
        change each result, including a tie. All other categories stay fixed. A dash means removing the
        entire count would leave that call unchanged.
      </p>
      {f.sides.map((s) => (
        <div key={s.side}>
          <h4 className={'side' + s.side}>{s.name}</h4>
          <table>
            <thead>
              <tr>
                <th>Category</th>
                <th>Units</th>
                <th>
                  1 fewer
                  <br />
                  pts lost
                </th>
                <th>Change round</th>
                <th>Change fight</th>
              </tr>
            </thead>
            <tbody>
              {rows
                .filter((x) => x.side === s.side)
                .map((row) => (
                  <tr key={row.factor}>
                    <td>{factors[row.factor]}</td>
                    <td>{units(row, row.units)}</td>
                    <td>
                      {row.last_point > 0 && row.last_point < 0.005 ? '<0.01' : fmt(row.last_point)}
                    </td>
                    <td>{units(row, row.round_change)}</td>
                    <td className={row.fight_change ? 'better' : ''}>{units(row, row.fight_change)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
          {!rows.some((x) => x.side === s.side) && <p>No positive scoring categories.</p>}
        </div>
      ))}
      <p>
        This tests the score formula. Changing an action in the cage could also change everything that
        followed.
      </p>
    </section>
  );
}

export default function Interactions({ f, n, select }) {
  if (!n) return <Summary {...{ f, select }} />;
  return (
    <>
      <section className="insightCard interaction keyInfo">
        <h3>Round {n} · Both sides of the exchange</h3>
        <p>
          Each baseline needs three earlier bouts against other opponents in this division and round.
          Next-round comparisons also require starting within five significant strikes and facing less of
          the listed action.
        </p>
        <p>
          <b>Association only.</b> Several actions can describe the same change. Don’t add these
          differences together.
        </p>
      </section>
      <div className="overview">
        {[1, 2].map((side) => (
          <History key={side} {...{ f, n, side }} />
        ))}
      </div>
      {!!f.decision && <Sensitivity f={f} n={n} />}
    </>
  );
}
