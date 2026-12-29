import test from 'node:test';
import assert from 'node:assert/strict';
import { publicCredit, sourceFor } from '../lib/credits.mjs';

const id = '0123456789abcdef';
const source = 'https://www.ufc.com/event/ufc-300';
test('public profile gets a page, never image content', () => {
  assert.deepEqual(publicCredit(id, { photo_card: 'ufc-300', photo: '/api/archive?photo=' + id }), {
    photoSource: source,
    photo: null,
  });
});
test('missing page leaves initials without guessed attribution', () => {
  assert.deepEqual(publicCredit(id, { photo: 'photo.png' }), { photo: null });
});
test('verified athlete source is preferred', () => {
  const bio = 'https://www.ufc.com/athlete/max-holloway';
  assert.equal(sourceFor(id, { source: bio, photo_card: 'ufc-300' }), bio);
});
for (const invalid of [
  source + '?x',
  source + '#y',
  source + '/../../other',
  source.replace('/event/', '/images/'),
  source.replace('.com', '.com.example.org'),
  source.replace('https:', 'http:'),
  'javascript:void(0)',
  'https://www.ufc.com/athlete/%2f',
]) {
  test('refuse untrusted source ' + invalid, () =>
    assert.equal(sourceFor(id, { source: invalid }), null),
  );
}
