'use client';
import { useState, useEffect, useRef } from 'react';
import { wordmark } from '../lib/wordmark';
import { family, paint, duration } from '../lib/animation.mjs';
import { flag, result, agreement, tally, technique, defaults, eventLabel, go } from '../lib/ui';
import { Archive, Details, Rankings, Modal, Guide, useData } from './Panels';

export function Icon({ name }) {
  const paths = {
    back: 'M7 3h3v3H7v2h12v4H7v2h3v3H7v-2H5v-2H3v-2H1V9h2V7h2V5h2z',
    archive: 'M1 2h18v6h-1v10H2V8H1zm2 2v2h14V4zm1 4v8h12V8zm3 2h6v2H7z',
    trophy:
      'M5 1h10v2h5v5h-2v2h-3v1h-2v2h-2v3h4v2H5v-2h4v-3H7v-2H5v-1H2V8H0V3h5zm0 4H2v2h1v1h2zm10 0v3h2V7h1V5zM7 3v5h2V3z',
    play: 'M3 1h4v2h3v2h3v2h3v2h3v2h-3v2h-3v2h-3v2H7v2H3z',
    detail: 'M2 1h16v18H2zm2 2v14h12V3zM6 6h8v2H6zm0 4h8v2H6zm0 4h5v1H6z',
    expand: 'M1 1h7v2H3v5H1zM12 1h7v7h-2V3h-5zM1 12h2v5h5v2H1zM17 12h2v7h-7v-2h5z',
    close:
      'M2 2h3v2h2v2h2v2h2V6h2V4h2V2h3v3h-2v2h-2v2h-2v2h2v2h2v2h2v3h-3v-2h-2v-2h-2v-2H9v2H7v2H5v2H2v-3h2v-2h2V11h2V9H6V7H4V5H2z',
  };
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path fill="currentColor" fillRule="evenodd" d={paths[name]} />
    </svg>
  );
}
function Title() {
  const ref = useRef(null);
  useEffect(() => {
    wordmark(ref.current);
  }, []);
  return (
    <section className="splash">
      <h1 aria-label="The Fourth Judge">
        <span className="the">
          <i />
          THE
          <i />
        </span>
        <canvas ref={ref} width="116" height="16">
          Fourth Judge
        </canvas>
      </h1>
      <p>Predicting the most unpredictable sport</p>
      <a className="gold start" href={'#fight/' + defaults.decision}>
        <Icon name="play" />
        Click to explore a world of UFC imagination
      </a>
    </section>
  );
}
function Corner({ side, number }) {
  const [failed, setFailed] = useState(false);
  return (
    <div className={'corner ' + (number === 1 ? 'red' : 'blue')}>
      <div className="portrait">
        {side.photo && !failed ? (
          <img alt="" referrerPolicy="no-referrer" src={side.photo} onError={() => setFailed(true)} />
        ) : (
          <span>
            {side.name
              .split(' ')
              .map((s) => s[0])
              .slice(0, 2)
              .join('')}
          </span>
        )}
      </div>
      <div>
        <span className="label">{number === 1 ? 'Red' : 'Blue'} corner</span>
        <h2>{side.name}</h2>
        <div className="record" title="UFC archive record through this event date">
          <span title={side.country}>{flag(side.code)}</span> UFC{' '}
          <strong>
            {[side.w, side.l, side.d].join('–')}
            {!!side.nc ? ' · ' + side.nc + ' NC' : ''}
          </strong>
        </div>
      </div>
    </div>
  );
}
function Duel({ fight, phase, done }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current,
      ctx = canvas.getContext('2d');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const motion =
      !fight.decision && !fight.technique && fight.method === 'KO/TKO'
        ? 'scramble'
        : family(fight.kind, fight.method + ' ' + (fight.technique || ''));
    const win = fight.decision ? fight.verdict?.winner_side : fight.official;
    const kit = fight.division.includes("Women's");
    const started = performance.now();
    let handle,
      previous = -1;
    function draw(now) {
      const elapsed = now - started;
      const t = phase === 'ready' ? -(elapsed + 1) : phase === 'done' ? duration + elapsed : elapsed;
      if (phase === 'running' && (elapsed >= duration || reduced)) {
        done('done');
        return;
      }
      if (previous < 0 || now - previous >= 1000 / (phase === 'ready' ? 10 : 24)) {
        paint(ctx, t, motion, win, kit, reduced);
        previous = now;
      }
      if (!reduced) handle = requestAnimationFrame(draw);
    }
    draw(started);
    return () => cancelAnimationFrame(handle);
  }, [fight, phase, done]);
  return (
    <canvas
      className="duel"
      width="184"
      height="88"
      ref={ref}
      aria-label="Red fox and blue wolf corner mascots"
      role="img"
    />
  );
}
function Outcome({ fight: f }) {
  const same = f.decision && agreement(f);
  return (
    <div className="outcome" role="status">
      <div className="label">{f.decision ? 'Model verdict' : 'Official result'}</div>
      <h2>
        {result(f, !!f.decision)}
        {f.decision ? ' · ' + tally(f.verdict) : ' wins'}
      </h2>
      {f.decision ? (
        <>
          <strong className={same ? 'agree' : 'disagree'}>
            {same ? 'Agrees' : 'Disagrees'} with official decision
          </strong>
          <p>
            Official · {result(f)} · {f.method.split(' - ')[1]}
          </p>
        </>
      ) : (
        <>
          <strong className="finish">{technique(f)}</strong>
          <p>
            {f.technique ? f.method + ' · ' : ''}Round {f.end_round} · {f.end_time}
          </p>
        </>
      )}
    </div>
  );
}
function Stage({ id, open }) {
  const { data: f, error } = useData('id=' + encodeURIComponent(id));
  const [phase, setPhase] = useState('ready');
  if (!f)
    return (
      <div className="loading">
        {error || 'Opening the archive…'}
        {error && (
          <button className="gold" onClick={() => open('archive')}>
            Choose another fight
          </button>
        )}
      </div>
    );
  const running = phase === 'running';
  return (
    <section className="stage">
      <div className="event">
        <span>{eventLabel(f)}</span>
        <i />
        {f.division}
        <i />
        {f.date}
      </div>
      <div className="match">
        <Corner side={f.sides[0]} number={1} />
        <b>VS</b>
        <Corner side={f.sides[1]} number={2} />
      </div>
      <div className="announcement" aria-live="polite">
        {phase === 'done' ? (
          <Outcome fight={f} />
        ) : running ? (
          <h2 className="clash">FIGHT!</h2>
        ) : (
          <div className="ready">
            <strong>
              {f.kind === 'decision' ? 'Decision' : f.kind === 'knockout' ? 'KO / TKO' : 'Submission'}
            </strong>
            <span>
              {f.event} · {f.end_round} {f.end_round === 1 ? 'round' : 'rounds'}
            </span>
          </div>
        )}
      </div>
      <Duel fight={f} phase={phase} done={setPhase} />
      <div className="dock">
        <button onClick={() => open('archive', f)} className="dark">
          <Icon name="archive" />
          Archive
        </button>
        <button className="gold run" onClick={() => setPhase(running ? 'done' : 'running')}>
          {!running && <Icon name="play" />}
          {running ? 'Skip' : phase === 'done' ? 'Replay' : 'Go'}
        </button>
        <button className="dark" onClick={() => open('details', f)}>
          <Icon name="detail" />
          Fight details
        </button>
      </div>
    </section>
  );
}
export default function Arcade() {
  const [route, setRoute] = useState('home'),
    [panel, setPanel] = useState(null),
    [full, setFull] = useState(false);
  const [filter, setFilter] = useState({ kind: 'decision', q: '', division: '', offset: 0 });
  const [year, setYear] = useState('2026'),
    [division, setDivision] = useState('');
  const home = route === 'home',
    elo = route === 'elo';
  function open(type, fight) {
    setPanel({ type, fight });
  }
  useEffect(() => {
    function sync() {
      const old = new URLSearchParams(location.search).get('fight');
      const hash = location.hash.slice(1) || (old ? 'fight/' + old : 'home');
      setPanel(null);
      setRoute(hash === 'elo' || hash.startsWith('fight/') ? hash : 'home');
      window.scrollTo(0, 0);
    }
    setFull(Boolean(document.fullscreenEnabled));
    sync();
    window.addEventListener('hashchange', sync);
    return () => window.removeEventListener('hashchange', sync);
  }, []);
  useEffect(() => {
    function keys(e) {
      if (panel || document.fullscreenElement || e.defaultPrevented) return;
      if (e.key === 'Escape') go('home');
      if (e.key === 'Enter' && e.target === document.body && home) go('fight/' + defaults.decision);
    }
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, [panel, home]);
  return (
    <div className={'shell ' + (home ? 'home' : elo ? 'elo' : 'fight')}>
      <div className="arena" aria-hidden="true" />
      <header>
        <nav>
          {!home && (
            <a href="#home">
              <Icon name="back" />
              Home
            </a>
          )}
          <button onClick={() => open('archive')}>
            <Icon name="archive" />
            Fight archive
          </button>
          {!elo && (
            <a href="#elo">
              <Icon name="trophy" />
              Elo rankings
            </a>
          )}
        </nav>
        <div className="tools">
          <button aria-label="How it works" className="help" onClick={() => open('help')}>
            ?
          </button>
          {full && (
            <button
              className="expand"
              aria-label="Toggle fullscreen"
              onClick={() => {
                (document.fullscreenElement
                  ? document.exitFullscreen()
                  : document.documentElement.requestFullscreen()
                ).catch(() => setFull(false));
              }}
            >
              <Icon name="expand" />
            </button>
          )}
        </div>
      </header>
      <main>
        {home ? (
          <Title />
        ) : elo ? (
          <Rankings
            {...{ year, setYear, division, setDivision }}
            onSelect={(name) => {
              setFilter({ kind: 'decision', q: name, division: '', offset: 0 });
              open('archive');
            }}
          />
        ) : (
          <Stage key={route} id={route.slice(6)} open={open} />
        )}
      </main>
      {panel && (
        <Modal
          title={{ archive: 'Fight archive', details: 'Fight details', help: 'How to play' }[panel.type]}
          close={() => setPanel(null)}
        >
          {panel.type === 'archive' ? (
            <Archive
              filter={filter}
              setFilter={setFilter}
              select={(key) => {
                setPanel(null);
                go('fight/' + key);
              }}
            />
          ) : panel.type === 'details' ? (
            <Details fight={panel.fight} />
          ) : (
            <Guide />
          )}
        </Modal>
      )}
    </div>
  );
}
