'use client';
import { useState, useEffect, useRef } from 'react';
import { wordmark } from '../lib/wordmark';
import { decisionCue, durationFor } from '../lib/choreography.mjs';
import { family, paint } from '../lib/animation.mjs';
import { flag, result, agreement, tally, technique, defaults, eventLabel, go } from '../lib/ui';
import { Archive, Details, Rankings, Modal, Guide, useData } from './Panels';

import { Fighters, Profile } from './Fighters';
import { ReplayMenu, TopFightsLink, TopFights } from './ReplayMenu';
import { Icon, Masthead } from './Masthead';
const reels = Object.values(defaults);
const idle = { decision: true, kind: 'decision', division: '', verdict: { winner_side: 0 } };
function Title({ index, step, search }) {
  const id = reels[index];
  const { data: f, error } = useData('id=' + id);
  const ref = useRef(null);
  useEffect(() => {
    wordmark(ref.current);
  }, []);
  return (
    <section className="splash">
      <div className="poster">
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
        <p>Explore past fights. Compare the judges’ calls with ours.</p>
        <form
          className="fightSearch"
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            search(new FormData(e.currentTarget).get('q').trim());
          }}
        >
          <input
            name="q"
            type="search"
            placeholder="Fighter or event"
            aria-label="Fighter, matchup or event"
            autoComplete="off"
            maxLength={90}
          />
          <button type="submit" className="gold">
            <svg
              viewBox="0 0 16 16"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden="true"
            >
              <circle cx="6.5" cy="6.5" r="4.8" />
              <path d="M10 10l5 5" />
            </svg>{' '}
            Find fights
          </button>
        </form>
      </div>
      <Duel fight={idle} phase="ready" />
      <div className="reel" role="group" aria-label="Featured replays">
        <button aria-label="Previous replay" onClick={() => step(-1)}>
          <Icon name="back" />
        </button>
        <a href={'#fight/' + id} aria-live="polite" aria-atomic="true">
          <small>
            <Icon name="play" /> Featured replay {f && <> · {eventLabel(f)}</>}
          </small>
          {f ? (
            <strong>
              {f.sides[0].name} <i>vs</i> {f.sides[1].name}
            </strong>
          ) : (
            <strong>{error || 'Loading replay…'}</strong>
          )}
        </a>
        <button aria-label="Next replay" onClick={() => step(1)}>
          <Icon name="forward" />
        </button>
      </div>
    </section>
  );
}
function Corner({ side, number }) {
  return (
    <div className={'corner ' + (number === 1 ? 'red' : 'blue')}>
      <div>
        <span className="label">{number === 1 ? 'Red' : 'Blue'} corner</span>
        <h2>
          <a href={'#fighter/' + side.id}>{side.name}</a>
        </h2>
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
  const win = fight.decision ? fight.verdict?.winner_side : fight.official;
  const presented = phase === 'done' && !!fight.decision;
  useEffect(() => {
    const canvas = ref.current,
      ctx = canvas.getContext('2d');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const motion =
      !fight.decision && !fight.technique && fight.method === 'KO/TKO'
        ? 'scramble'
        : family(fight.kind, fight.method + ' ' + (fight.technique || ''));
    const duration = durationFor(motion);
    const kit = fight.division.includes("Women's");
    const started = performance.now();
    let handle;
    // Keep idle work low, but let the exchange follow the display's frame
    // clock. Preserve fractional frame time on high refresh rate displays.
    const interval = 1000 / (phase === 'ready' ? 15 : 60);
    let next = started;
    function draw(now) {
      const elapsed = Math.max(0, now - started);
      if (phase === 'running' && (elapsed >= duration || reduced)) {
        done('done');
        return;
      }
      if (now + 0.5 >= next) {
        const t = phase === 'ready' ? -(elapsed + 1) : phase === 'done' ? duration + elapsed : elapsed;
        paint(ctx, t, motion, win, kit, reduced);
        next = started + (Math.floor((elapsed + 0.5) / interval) + 1) * interval;
      }
      if (!reduced && !presented) handle = requestAnimationFrame(draw);
    }
    draw(started);
    return () => cancelAnimationFrame(handle);
  }, [fight, phase, done, presented, win]);
  return (
    <canvas
      className="duel"
      width="552"
      height="264"
      ref={ref}
      aria-label={
        presented
          ? win
            ? 'The referee raises the ' +
              (win === 1 ? 'red' : 'blue') +
              ' corner’s hand for the Fourth Judge decision.'
            : 'The referee stands between both fighters. Neither hand is raised.'
          : 'Two fictional arcade fighters in red and blue'
      }
      role="img"
    />
  );
}
function ReplayCall({ decision }) {
  const [announcing, setAnnouncing] = useState(false);
  useEffect(() => {
    if (!decision) return;
    const cue = setTimeout(() => setAnnouncing(true), decisionCue);
    return () => clearTimeout(cue);
  }, [decision]);
  return <h2 className="clash">{announcing ? 'Decision' : 'FIGHT!'}</h2>;
}

function Outcome({ fight: f }) {
  const same = f.decision && agreement(f);
  return (
    <div className="outcome" role="status">
      <div className="label">{f.decision ? 'Fourth Judge · Decision' : 'Official winner'}</div>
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
            Official result · {result(f)} · {f.method.split(' - ')[1]}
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
          <ReplayCall decision={f.decision} />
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
        {phase === 'done' ? (
          <>
            <button className="gold run diveButton" onClick={() => open('details', f)}>
              Fight stats <Icon name="forward" />
            </button>
            <button className="dark" onClick={() => setPhase('running')}>
              <Icon name="play" /> Replay
            </button>
          </>
        ) : (
          <>
            <button className="gold run" onClick={() => setPhase(running ? 'done' : 'running')}>
              {!running && <Icon name="play" />}
              {running ? 'Skip' : 'Play'}
            </button>
            <button className="dark" onClick={() => open('details', f)}>
              <Icon name="detail" />
              Fight stats
            </button>
          </>
        )}
      </div>
    </section>
  );
}
export default function Arcade() {
  const [index, setIndex] = useState(0);
  function step(delta) {
    setIndex((n) => (n + delta + reels.length) % reels.length);
  }
  const [route, setRoute] = useState('home'),
    [panel, setPanel] = useState(null),
    [full, setFull] = useState(false);
  const [roster, setRoster] = useState({ q: '', division: '', offset: 0 });
  const [filter, setFilter] = useState({ kind: 'all', q: '', division: '', offset: 0 });
  const [year, setYear] = useState('latest'),
    [division, setDivision] = useState('');
  const home = route === 'home',
    elo = route === 'elo';
  function search(q) {
    setFilter({ kind: 'all', q, division: '', offset: 0 });
    open('archive');
  }
  function open(type, fight) {
    setPanel({ type, fight });
  }
  useEffect(() => {
    function sync() {
      const old = new URLSearchParams(location.search).get('fight');
      const hash = location.hash.slice(1) || (old ? 'fight/' + old : 'home');
      const disagreements = hash === 'disagreements';
      if (disagreements) setFilter({ kind: 'disagreement', q: '', division: '', offset: 0 });
      setPanel(disagreements || hash === 'archive' ? { type: 'archive' } : null);
      setRoute(
        ['elo', 'fighters', 'top-fights'].includes(hash) || /^(fight|fighter)\/[a-f0-9]{16}$/.test(hash)
          ? hash
          : 'home',
      );
      window.scrollTo(0, 0);
    }
    setFull(Boolean(document.fullscreenEnabled));
    sync();
    window.addEventListener('hashchange', sync);
    return () => window.removeEventListener('hashchange', sync);
  }, []);
  useEffect(() => {
    function keys(e) {
      if (panel || e.defaultPrevented || e.altKey || e.metaKey || e.ctrlKey) return;
      if (e.key === 'Escape' && !document.fullscreenElement) go('home');
      if (!home || e.target !== document.body) return;
      if (e.key === 'Enter') go('fight/' + reels[index]);
      if (e.key === 'ArrowLeft') step(-1);
      if (e.key === 'ArrowRight') step(1);
    }
    window.addEventListener('keydown', keys);
    return () => window.removeEventListener('keydown', keys);
  }, [panel, home, index]);
  return (
    <div className={'shell ' + (home ? 'home' : route.startsWith('fight/') ? 'fight' : 'elo')}>
      <div className="arena" aria-hidden="true" />
      <Masthead section={route} onArchive={() => open('archive')}>
        <TopFightsLink active={route === 'top-fights'} />
        <ReplayMenu>
          <button onClick={() => open('help')}>How it works</button>
          {full && (
            <button
              onClick={() => {
                (document.fullscreenElement
                  ? document.exitFullscreen()
                  : document.documentElement.requestFullscreen()
                ).catch(() => setFull(false));
              }}
            >
              Toggle fullscreen
            </button>
          )}
        </ReplayMenu>
      </Masthead>
      <main>
        {home ? (
          <Title index={index} step={step} search={search} />
        ) : route === 'fighters' ? (
          <Fighters filters={roster} change={setRoster} />
        ) : route.startsWith('fighter/') ? (
          <Profile key={route} id={route.slice(8)} />
        ) : route === 'top-fights' ? (
          <TopFights archive={() => search('')} />
        ) : elo ? (
          <Rankings {...{ year, setYear, division, setDivision }} onSelect={search} />
        ) : (
          <Stage key={route} id={route.slice(6)} open={open} />
        )}
      </main>
      <a
        className="developerKey"
        href="/apex"
        aria-label="Developer key · The Apex"
        title="Developer access to The Apex"
      >
        <svg viewBox="0 0 20 16" fill="currentColor" aria-hidden="true">
          <path
            fillRule="evenodd"
            d="M3 2h7v2h2v2h8v6h-3v-2h-2v2h-3v-2h-1v2H9v2H3v-2H1V4h2zm1 4v4h4V6z"
          />
        </svg>
        <span>Dev</span>
      </a>
      {panel && (
        <Modal
          wide={panel.type === 'details'}
          title={{ archive: 'Fight archive', details: 'Fight stats', help: 'How it works' }[panel.type]}
          close={() => {
            setPanel(null);
            if (['#disagreements', '#archive'].includes(location.hash))
              history.replaceState(null, '', '#home');
          }}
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
