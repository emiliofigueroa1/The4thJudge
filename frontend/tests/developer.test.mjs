// Exercise the server boundary with an invented key and frozen time. No credentials on disk.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { unlock, authorized, lifetime } from '../lib/developer.mjs';
const key = 'ab'.repeat(32),
  time = 1700000000000;
const local = {
  host: '127.0.0.1:3007',
  origin: 'http://127.0.0.1:3007',
  'sec-fetch-site': 'same-origin',
};
const header = (changes) => new Headers({ ...local, ...changes });
const ticket = unlock(header(), key, key, time);
const ok = (changes = {}, value = ticket, write = false, now = time) =>
  authorized(header(changes), value, write, key, now);
test('sign-in issues a session rather than the key', () => {
  assert.ok(ticket);
  assert.ok(!ticket.includes(key));
});
test('randomized sessions differ', () => assert.notEqual(ticket, unlock(header(), key, key, time)));
test('valid read', () => assert.ok(ok()));
test('review requires same origin', () => assert.ok(ok({}, ticket, true)));
test('missing key fails closed', () => assert.equal(unlock(header(), '', '', time), null));
test('wrong key', () => assert.equal(unlock(header(), 'bb'.repeat(32), key, time), null));
test('session cannot serve as login key', () => assert.equal(unlock(header(), ticket, key, time), null));
test('a key in a cookie does not grant access', () => assert.ok(!ok({}, key)));
test('key rotation revokes older sessions', () =>
  assert.ok(!authorized(header(), ticket, false, 'cb'.repeat(32), time)));
test('expiration is inclusive', () => assert.ok(!ok({}, ticket, false, time + lifetime * 1000)));
test('last valid millisecond', () => assert.ok(ok({}, ticket, false, time + lifetime * 1000 - 1)));
test('missing session', () => assert.ok(!ok({}, null)));
test('another local port cannot reuse session', () =>
  assert.ok(!ok({ host: '127.0.0.1:3002', origin: 'http://127.0.0.1:3002' })));
test('remote origin denied', () => assert.ok(!ok({ origin: 'https://example.invalid' })));
test('cross-site request denied', () => assert.ok(!ok({ 'sec-fetch-site': 'cross-site' })));
test('wrong host denied', () => assert.ok(!ok({ host: 'example.invalid' })));
test('no browser origin on review denied', () =>
  assert.ok(!authorized(new Headers({ host: local.host }), ticket, true, key, time)));
test('navigation allowed with a session', () =>
  assert.ok(
    authorized(new Headers({ host: local.host, 'sec-fetch-site': 'none' }), ticket, false, key, time),
  ));
test('unsigned expiration invalid', () => assert.ok(!ok({}, '1900000000000' + ticket.slice(13))));
test('partial signature invalid', () => assert.ok(!ok({}, ticket.slice(0, -1))));
