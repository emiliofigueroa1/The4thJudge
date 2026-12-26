'use client';
import { useEffect, useState } from 'react';
export function Icon({ name }) {
  const paths = {
    lab: 'M6 1h8v2h-1v5l6 9v2H1v-2l6-9V3H6zm3 2v6l-2 3h6l-2-3V3zM7 14v2h2v-2zm4 1v2h2v-2z',
    forward: 'M10 3h3v3h2v2h2v2h2v2h-2v2h-2v2h-2v2h-3v-3h2v-2H1V9h11V7h-2z',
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
function ApexLink() {
  const [count, setCount] = useState(0);
  useEffect(() => {
    const refresh = () =>
      fetch('/api/apex?badge=1', { cache: 'no-store' })
        .then((res) => (res.ok ? res.json() : null))
        .then((data) => setCount(data?.count || 0))
        .catch(() => {});
    refresh();
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, []);
  return (
    <a className="apexLink" href="/apex">
      <Icon name="lab" />
      The Apex{!!count && <small>{count}</small>}
    </a>
  );
}

export function Masthead({ section, onArchive, children }) {
  const lab = section === 'apex';
  const archive = (
    <>
      <Icon name="archive" />
      <span>
        <span className="longLabel">Fight archive</span>
        <span className="shortLabel">Archive</span>
      </span>
    </>
  );
  return (
    <header className="mast">
      <a href="/#home" className="brand" aria-label="The Fourth Judge home">
        <svg viewBox="0 0 32 32" aria-hidden="true" shapeRendering="crispEdges">
          <path fill="#ff505c" d="M16 0H8v3H5v2H3v3H0v16h3v3h2v2h3v3h8z" />
          <path fill="#418aff" d="M16 0h8v3h3v2h2v3h3v16h-3v3h-2v2h-3v3h-8z" />
          <path fill="#080b16" d="M10 3h12v3h4v4h3v12h-3v4h-4v3H10v-3H6v-4H3V10h3V6h4z" />
          <path fill="#fff" d="M12 8h4v4h-2v3h-2v2h5V9h4v8h3v4h-3v4h-4v-4H8v-6h2v-3h2z" />
        </svg>
        <span>Fourth Judge</span>
      </a>
      <nav aria-label="Main">
        {lab ? (
          <a href="/#archive" aria-label="Fight archive">
            {archive}
          </a>
        ) : (
          <button aria-label="Fight archive" onClick={onArchive}>
            {archive}
          </button>
        )}
        <a href="/#elo" aria-current={section === 'elo' ? 'page' : undefined}>
          <Icon name="trophy" />{' '}
          <span>
            Elo<span className="longLabel"> rankings</span>
          </span>
        </a>
        {lab ? (
          <a className="apexLink" href="/apex" aria-current="page">
            <Icon name="lab" />
            The Apex
          </a>
        ) : (
          <ApexLink />
        )}
      </nav>
      <div className="tools">{children}</div>
    </header>
  );
}
