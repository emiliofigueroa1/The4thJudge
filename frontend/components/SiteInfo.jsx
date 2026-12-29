'use client';

import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { browserPrivacy } from '../lib/consent.mjs';
import '../app/site-info.css';

const Measurement = createContext(false);
export const useMeasurement = () => useContext(Measurement);
const pages = { privacy: 'Privacy & cookies', sources: 'Sources & rights', model: 'Model & AI' };
export function openInfo(page = 'privacy') {
  window.dispatchEvent(new CustomEvent('fourth-info', { detail: page }));
}

function Link({ href, children }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children} ↗
    </a>
  );
}

function Sources() {
  return (
    <>
      <h3>Independent fight archive</h3>
      <p>
        The Fourth Judge is an independent fan project. UFC and its affiliates do not sponsor, endorse or
        operate it. Names and marks identify the events and athletes covered. Their owners retain their
        rights.
      </p>
      <h3>Results and round statistics</h3>
      <p>
        We compare data from <Link href="https://ufcstats.com/">UFCStats</Link>,{' '}
        <Link href="https://statleaders.ufc.com/">UFC Record Book</Link> and{' '}
        <Link href="https://github.com/Greco1899/scrape_ufc_stats">Greco1899’s historical archive</Link>.
        Coverage varies by event. Records shown here reflect the archive and may differ from a fighter’s
        complete career.
      </p>
      <h3>Scorecards</h3>
      <p>
        Sources include <Link href="https://www.ufc.com/">UFC</Link>,{' '}
        <Link href="https://mmadecisions.com/">MMA Decisions</Link> and{' '}
        <Link href="https://github.com/Jadevit/fight-canon-db">Fight Canon</Link>. Official results,
        individual judges’ cards and our statistical verdicts can differ. A missing card is not a draw.
      </p>
      <h3>Fighter references and artwork</h3>
      <p>
        Fighter profiles use career statistics. A UFC source link opens the athlete or event page
        recorded for that fighter. The listing can be from another event. The original rights holders
        retain their rights in the photos on those pages. Arcade characters and scenes are illustrations,
        not fight footage.
      </p>
      <h3>Typefaces</h3>
      <p>
        <Link href="/pixel-OFL.txt">Pixelify Sans</Link> and{' '}
        <Link href="/press-OFL.txt">Press Start 2P</Link> are served locally under the SIL Open Font
        License.
      </p>
    </>
  );
}

function Model() {
  return (
    <>
      <h3>How we reach a verdict</h3>
      <p>
        Our scoring engine weighs recorded actions, such as landed strikes, knockdowns, completed
        takedowns and control, to score each fighter out of 100 per round. It compares the round scores
        to pick a winner. Elo rankings summarize past results.
      </p>
      <h3>Where AI comes in</h3>
      <p>
        AI tools assisted with development, testing and research. The displayed verdicts come from
        programmed statistical rules. A conversational AI does not watch these bouts or judge your
        scorecard.
      </p>
      <h3>What the numbers miss</h3>
      <p>
        Counts alone cannot establish force, injury, intent or the full sequence of events. The model can
        be wrong. A disagreement is a reason to look closer, not proof of a judging error. These scores
        are unofficial and for discussion.
      </p>
    </>
  );
}

async function preference(choice) {
  const res = await fetch('/api/preferences', {
    method: choice ? 'POST' : 'GET',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: choice ? { 'X-Fourth-Analytics': choice } : {},
  });
  if (!res.ok) throw Error();
  const result = await res.json();
  if (!['yes', 'no', 'blocked', 'unset'].includes(result.choice)) throw Error();
  return result.choice;
}

export default function SiteInfo({ children, online = false, community = false }) {
  const [page, show] = useState(null);
  const [choice, set] = useState('loading');
  const [busy, wait] = useState(false);
  const [error, fail] = useState(false);
  const dialog = useRef(null);
  const content = useRef(null);
  const serial = useRef(0);
  const channel = useRef(null);
  const blocked = choice === 'blocked';
  useEffect(() => {
    function open(e) {
      if (Object.hasOwn(pages, e.detail)) show(e.detail);
    }
    window.addEventListener('fourth-info', open);
    return () => window.removeEventListener('fourth-info', open);
  }, []);
  useEffect(() => {
    if (!page) return;
    const d = dialog.current;
    if (!d.open) d.showModal();
    content.current.scrollTop = 0;
  }, [page]);
  useEffect(() => {
    if (!online) return;
    async function sync() {
      const n = ++serial.current;
      try {
        const value = browserPrivacy(navigator) ? 'blocked' : await preference();
        if (n === serial.current) set(value);
      } catch {
        if (n === serial.current) set('unset');
      }
    }
    sync();
    if (typeof BroadcastChannel === 'function') {
      channel.current = new BroadcastChannel('fourth-consent');
      channel.current.onmessage = sync;
    }
    window.addEventListener('pageshow', sync);
    window.addEventListener('focus', sync);
    return () => {
      serial.current++;
      channel.current?.close();
      window.removeEventListener('focus', sync);
      window.removeEventListener('pageshow', sync);
    };
  }, [online]);
  async function choose(which) {
    if (busy || blocked) return;
    serial.current++;
    wait(true);
    fail(false);
    if (which === 'no') set('pending');
    try {
      const saved = await preference(which);
      // Never start measuring if the browser declined the preference cookie.
      const value = await preference();
      if (value !== saved) throw Error();
      serial.current++;
      set(browserPrivacy(navigator) ? 'blocked' : value);
      channel.current?.postMessage('refresh');
    } catch {
      serial.current++;
      set(which === 'no' ? 'local-only' : 'unset');
      fail(true);
    } finally {
      wait(false);
    }
  }
  const buttons = (
    <div className="infoOptions">
      <button disabled={busy} aria-pressed={choice === 'no'} onClick={() => choose('no')}>
        Essential only
      </button>
      <button disabled={busy} aria-pressed={choice === 'yes'} onClick={() => choose('yes')}>
        Allow analytics
      </button>
    </div>
  );
  const issue = error && (
    <p role="alert">We couldn’t save your choice. Analytics are off for this page. Please try again.</p>
  );
  return (
    <Measurement.Provider value={online && choice === 'yes'}>
      {children}
      <footer className="siteLinks" data-privacy="">
        <span>Independent fan project · Unofficial scores</span>
        {Object.entries(pages).map(([key, name]) => (
          <button key={key} onClick={() => show(key)}>
            {name}
          </button>
        ))}
      </footer>
      {online && choice === 'unset' && !page && (
        <aside className="cookieAsk" aria-label="Cookie choices" data-privacy="">
          <div>
            <b>Cookie choices</b>
            <p>
              Essential storage keeps your scorecards. Optional analytics count replay views, visits and
              clicks.{' '}
              <button className="infoText" onClick={() => show('privacy')}>
                Privacy details
              </button>
            </p>
            {issue}
          </div>
          {buttons}
        </aside>
      )}
      {page && (
        <dialog
          ref={dialog}
          className="siteInfo"
          aria-labelledby="infoName"
          data-privacy=""
          onKeyDown={(e) => e.stopPropagation()}
          onClose={() => show(null)}
          onClick={(e) => {
            if (e.target === dialog.current) dialog.current.close();
          }}
        >
          <div className="infoInner">
            <header>
              <h2 id="infoName">{pages[page]}</h2>
              <button aria-label="Close information" onClick={() => dialog.current.close()}>
                ×
              </button>
            </header>
            <nav aria-label="Site information">
              {Object.entries(pages).map(([key, name]) => (
                <button
                  key={key}
                  aria-current={page === key ? 'page' : undefined}
                  onClick={() => show(key)}
                >
                  {name}
                </button>
              ))}
            </nav>
            <div className="infoBody" ref={content} tabIndex={0}>
              {page === 'sources' ? (
                <Sources />
              ) : page === 'model' ? (
                <Model />
              ) : (
                <>
                  <h3>Analytics {choice === 'yes' ? 'on' : 'off'}</h3>
                  {online ? (
                    <>
                      <p>
                        By default we only use storage needed for features you request. Optional
                        analytics help us count visitors, views, popular fights, clicks and errors.
                        Either choice lets you use the whole site.
                      </p>
                      {blocked ? (
                        <p>
                          Your browser’s privacy signal disables analytics. We honor Global Privacy
                          Control and Do Not Track.
                        </p>
                      ) : (
                        buttons
                      )}
                      <p role="status">
                        {choice === 'yes'
                          ? 'You can switch to essential only at any time.'
                          : choice === 'no'
                            ? 'Essential only. Your activity cookie has been cleared.'
                            : 'Optional analytics are off.'}
                      </p>
                      {issue}
                      <h3>Cookies and retention</h3>
                      <p>
                        We remember your choice for 180 days. The public Top fights list uses combined
                        view totals and hides exact counts. If enabled, a random 30-day activity cookie
                        helps count visits, interactions, viewed fights, broad referral sources and
                        browser faults. We keep traffic statistics for about 31 days. Turning analytics
                        off stops future collection and clears that cookie. Past counts remain.
                      </p>
                    </>
                  ) : (
                    <p>
                      This local preview does not collect visitor analytics. The public site offers
                      optional analytics which are off until you choose to allow them.
                    </p>
                  )}
                  {community && (
                    <>
                      <h3>Your scorecards</h3>
                      <p>
                        When you play, a random browser cookie lasts up to 400 days after use. It links
                        cards, limits repeat votes and restores streaks. This browser also saves daily
                        results and read notices. Unfinished cards use tab storage. Clear site data to
                        remove local copies. This does not delete server records.
                      </p>
                      <p>
                        We retain submitted cards for saved history and community totals. First votes can
                        appear in the public feed with the matchup, pick, mode and approximate time. We
                        don’t display your browser ID. Cards and feedback currently have no automatic
                        deletion date.
                      </p>
                      <h3>Feedback and service providers</h3>
                      <p>
                        A one-minute cookie limits repeated messages. We store messages and optional
                        ratings for review. The owner receives them through Gmail. Leave out sensitive
                        information. We don’t send your entries to a generative AI service or sell them
                        to advertisers.
                      </p>
                    </>
                  )}
                  <h3>Running the site</h3>
                  <p>
                    Requests reveal network information such as an IP address to the host. Service
                    checks, security logs and server errors are independent of optional analytics.
                    Encrypted backups can retain earlier records. Following a source link or sharing a
                    result uses the other service’s privacy terms.
                  </p>
                  <p>
                    This is a general-audience sports site. Children under 13 should not submit cards or
                    messages.
                  </p>
                </>
              )}
              {community && (
                <div className="infoContact">
                  <h3>Questions, corrections or removal requests</h3>
                  <p>
                    Contact the site owner through{' '}
                    <a href="#feedback" onClick={() => dialog.current.close()}>
                      Feedback → Privacy or rights
                    </a>
                    . Identify the page or fight and describe the issue. Never include passwords or
                    private keys.
                  </p>
                </div>
              )}
            </div>
          </div>
        </dialog>
      )}
    </Measurement.Provider>
  );
}
