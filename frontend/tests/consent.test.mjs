import test from 'node:test';
import assert from 'node:assert/strict';
import {
  ACTIVITY,
  CHOICE,
  POLICY,
  permitted,
  readChoice,
  browserPrivacy,
  setChoice,
} from '../lib/consent.mjs';

function cookies(value) {
  const values = new Map([
    [CHOICE, { value }],
    [ACTIVITY, { value: 'old-id' }],
  ]);
  return {
    get: (key) => values.get(key),
    set: (key, v, opts) => values.set(key, { value: v, ...opts }),
  };
}
for (const choice of [undefined, '', 'yes', 'v0.yes', 'v1.no', 'v1.yes.more', 'YES']) {
  test('off by default for ' + choice, () =>
    assert.equal(permitted(new Headers(), cookies(choice)), false),
  );
}
for (const key of ['DNT', 'Sec-GPC']) {
  test(key + ' takes precedence over an older approval', () =>
    assert.equal(permitted(new Headers({ [key]: '1' }), cookies('v1.yes')), false),
  );
}
test('client honors both privacy signals', () => {
  assert.ok(browserPrivacy({ doNotTrack: '1' }));
  assert.ok(browserPrivacy({ globalPrivacyControl: true }));
  assert.equal(browserPrivacy({}), false);
});
test('opt in is scoped, versioned and expiring', () => {
  const jar = cookies();
  assert.ok(setChoice(jar, 'yes', false));
  const row = jar.get(CHOICE);
  assert.equal(row.value, POLICY + '.yes');
  assert.ok(row.httpOnly && row.secure && row.path === '/' && row.maxAge === 15552000);
  assert.equal(permitted(new Headers(), jar), true);
});
test('changing your mind retires the activity ID without touching a player cookie', () => {
  const jar = cookies('v1.yes');
  jar.set('player', 'keep');
  assert.ok(setChoice(jar, 'no', false));
  assert.equal(jar.get(ACTIVITY).maxAge, 0);
  assert.equal(jar.get('player').value, 'keep');
  assert.equal(permitted(new Headers(), jar), false);
});
test('protected browser refuses a forged allow action', () => {
  const jar = cookies();
  setChoice(jar, 'yes', true);
  assert.equal(readChoice(jar.get(CHOICE).value), 'no');
});
test('unsupported value never writes', () => {
  const jar = cookies();
  assert.equal(setChoice(jar, 'allow', false), false);
  assert.equal(jar.get(CHOICE).value, undefined);
});
