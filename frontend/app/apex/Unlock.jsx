'use client';
import { useActionState } from 'react';
import { enterLab } from './session';
import { Masthead } from '../../components/Masthead';

export default function Unlock() {
  const [error, submit, pending] = useActionState(enterLab, null);
  return (
    <>
      <Masthead section="apex">
        <a href="/">Back to fights</a>
      </Masthead>
      <main className="apex">
        <section className="axHero">
          <div>
            <span>Developer access</span>
            <h1>THE APEX</h1>
          </div>
        </section>
        <form className="axPanel axUnlock" action={submit}>
          <h2>Unlock the decision lab</h2>
          <p>
            Open <strong>Developer Key.command</strong> in the project folder on this Mac. Paste the key
            below to review experiments for four hours.
          </p>
          <label htmlFor="labKey">Developer key</label>
          <input
            id="labKey"
            name="key"
            type="password"
            autoComplete="off"
            required
            maxLength={64}
            spellCheck={false}
          />
          {error && <p role="alert">{error}</p>}
          <div className="axBtns">
            <button className="axPrimary" disabled={pending}>
              {pending ? 'Checking…' : 'Unlock lab'}
            </button>
            <a href="/">Return to the arcade</a>
          </div>
        </form>
      </main>
    </>
  );
}
