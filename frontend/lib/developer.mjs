// Local access only. The separate API token must never double as a developer key.
// A short-lived, host-bound signature is stored in the cookie, never the key.
import { createHmac, timingSafeEqual, randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { isLocal } from './apex.mjs';

export const sessionName = 'judge_lab';
export const lifetime = 4 * 60 * 60;
const keyPattern = /^[0-9a-f]{64}$/;
function localKey() {
  try {
    return readFileSync(resolve('../runtime/apex-state/access.key'), 'utf8').trim();
  } catch {
    return '';
  }
}

function matches(a, b) {
  return (
    typeof a === 'string' &&
    typeof b === 'string' &&
    keyPattern.test(a) &&
    keyPattern.test(b) &&
    timingSafeEqual(Buffer.from(a, 'hex'), Buffer.from(b, 'hex'))
  );
}
function sign(key, host, payload) {
  return createHmac('sha256', key).update(['lab-v1', host, payload].join('|')).digest('hex');
}

export function unlock(headers, supplied, key = localKey(), now = Date.now()) {
  if (!isLocal(headers, true) || !matches(supplied, key)) return null;
  const payload = now + lifetime * 1000 + '.' + randomBytes(12).toString('hex');
  return payload + '.' + sign(key, headers.get('host'), payload);
}

export function authorized(headers, cookie, write = false, key = localKey(), now = Date.now()) {
  if (!isLocal(headers, write) || !keyPattern.test(key) || typeof cookie !== 'string') return false;
  const parts = /^(\d{13})\.([a-f0-9]{24})\.([a-f0-9]{64})$/.exec(cookie);
  if (!parts || Number(parts[1]) <= now) return false;
  return matches(parts[3], sign(key, headers.get('host'), parts[1] + '.' + parts[2]));
}
