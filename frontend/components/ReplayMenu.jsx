'use client';
import { useState, useEffect, useRef, useId } from 'react';
import '../app/replay-menu.css';

import { useData } from './Panels';
import { defaults, eventLabel } from '../lib/ui';

export function TopFightsLink({ active }) {
  return (
    <a className="topFightsLink" href="#top-fights" aria-current={active ? 'page' : undefined}>
      <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
        <path d="M1 9h3v5H1zM6 6h3v8H6zM11 2h3v12h-3z" />
      </svg>
      Top fights
    </a>
  );
}

// A new site may not have enough qualifying views to produce any rankings.
// Keep editorial picks separate and never imply that they received votes or views.
function FeaturedReplay({ id }) {
  const { data } = useData('id=' + id);
  if (!data) return null;
  return (
    <Matchup
      id={id}
      red={data.sides[0].name}
      blue={data.sides[1].name}
      date={eventLabel(data) + ' · ' + data.date}
    />
  );
}

function Matchup({ id, red, blue, date, rank }) {
  return (
    <li>
      <a href={'#fight/' + id}>
        {rank && <b>0{rank}</b>}
        <span>
          {red} <i>vs</i> {blue}
          <small>{date}</small>
        </span>
        <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
          <path d="M3 1v14l12-7z" />
        </svg>
      </a>
    </li>
  );
}

export function TopFights({ archive }) {
  const [rows, set] = useState(null);
  const [failed, fail] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/top-fights', { cache: 'no-store', credentials: 'omit', signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((data) => {
        if (!Array.isArray(data)) throw Error();
        if (!controller.signal.aborted) set(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) fail(true);
      });
    return () => controller.abort();
  }, [attempt]);
  return (
    <section className="topPage" aria-labelledby="topHeading">
      <div className="topPanel">
        <small>Most viewed replays · Last 7 days</small>
        <h1 id="topHeading">Top fights</h1>
        {failed ? (
          <p role="status">
            Rankings are unavailable.{' '}
            <button
              onClick={() => {
                fail(false);
                retry((n) => n + 1);
              }}
            >
              Try again
            </button>
          </p>
        ) : !rows ? (
          <p role="status">Loading replays…</p>
        ) : rows.length ? (
          <ol>
            {rows.map((row, i) => (
              <Matchup key={row.id} {...row} rank={i + 1} />
            ))}
          </ol>
        ) : (
          <>
            <p role="status">
              No replay has reached five counted views in the last seven days. Try a featured fight while
              the standings fill up.
            </p>
            <h2>Featured replays</h2>
            <ul>
              {Object.values(defaults).map((id) => (
                <FeaturedReplay key={id} id={id} />
              ))}
            </ul>
          </>
        )}
        <div className="topFooter">
          <p>Only views with analytics enabled count. Updated on a rolling seven-day window (UTC).</p>
          <button className="gold" onClick={archive}>
            Fight archive →
          </button>
        </div>
      </div>
    </section>
  );
}

export function ReplayMenu({ children }) {
  const [open, show] = useState(false);
  const trigger = useRef(null),
    panel = useRef(null),
    id = useId();
  function dismiss() {
    show(false);
    trigger.current?.focus();
  }
  useEffect(() => {
    if (!open) return;
    const outside = (e) => {
      if (!panel.current?.contains(e.target)) show(false);
    };
    const escape = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        dismiss();
      }
    };
    const hide = () => show(false);
    document.addEventListener('keydown', escape);
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    window.addEventListener('hashchange', hide);
    return () => {
      document.removeEventListener('keydown', escape);
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', outside);
      window.removeEventListener('hashchange', hide);
    };
  }, [open]);
  return (
    <div className="replayMenu" ref={panel}>
      <button
        ref={trigger}
        className="moreTrigger"
        aria-label={open ? 'Close site menu' : 'Open site menu'}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => show(!open)}
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
          <path d={open ? 'M5 5l14 14M5 19L19 5' : 'M2 5h20M2 12h20M2 19h20'} />
        </svg>
      </button>
      {open && (
        <div
          className="replaySheet"
          id={id}
          onClick={(e) => {
            if (e.target.closest('button,a')) dismiss();
          }}
        >
          <div className="menuExtras" data-privacy="">
            {children}
          </div>
        </div>
      )}
    </div>
  );
}
