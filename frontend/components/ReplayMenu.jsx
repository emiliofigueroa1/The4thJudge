'use client';
import { useState, useEffect, useRef, useId } from 'react';
import '../app/replay-menu.css';

// This menu is separate from the voting board. The aggregate route never returns visitor counts.
export function ReplayMenu({ children, archive }) {
  const [open, show] = useState(false);
  const [rows, set] = useState(null);
  const [failed, fail] = useState(false);
  const trigger = useRef(null),
    panel = useRef(null),
    id = useId();
  function dismiss() {
    show(false);
    trigger.current?.focus();
  }
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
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
    fail(false);
    fetch('/api/top-fights', { cache: 'no-store', credentials: 'omit', signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((data) => {
        if (!controller.signal.aborted && Array.isArray(data)) set(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) fail(true);
      });
    return () => {
      controller.abort();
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
          <div className="replayHeading">
            <strong>Top fights</strong>
            <span>7 days</span>
          </div>
          <p>Most viewed replays · Past 7 UTC days</p>
          {failed ? (
            <p role="status">Replay rankings are unavailable right now.</p>
          ) : !rows ? (
            <p role="status">Loading replays…</p>
          ) : rows.length ? (
            <ol>
              {rows.map(({ id, red, blue, date }, i) => (
                <li key={id}>
                  <a href={'/#fight/' + id}>
                    <b>0{i + 1}</b>
                    <span>
                      {red} vs. {blue}
                      <small>{date}</small>
                    </span>
                    <i aria-hidden="true">›</i>
                  </a>
                </li>
              ))}
            </ol>
          ) : (
            <p className="rankWait">
              A fight appears here after five counted views. Only visits with analytics enabled count.
            </p>
          )}
          <button className="viewAll" onClick={archive}>
            Browse fight archive <span aria-hidden="true">→</span>
          </button>
          <div className="menuExtras" data-privacy="">
            {children}
          </div>
        </div>
      )}
    </div>
  );
}
