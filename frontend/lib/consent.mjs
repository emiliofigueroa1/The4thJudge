// Unknown values, unavailable state and privacy signals always disable measurement.
export const CHOICE = '__Host-fourth_choice';
export const ACTIVITY = '__Host-fourth_activity';
export const POLICY = 'v1';
export const lifetime = 180 * 86400;
export function requestedPrivacy(headers) {
  return headers.get('DNT') === '1' || headers.get('Sec-GPC') === '1';
}
export function browserPrivacy(browser) {
  return browser.globalPrivacyControl === true || browser.doNotTrack === '1';
}
export function readChoice(value, protectedBrowser = false) {
  if (protectedBrowser) return 'blocked';
  if (value === POLICY + '.yes') return 'yes';
  if (value === POLICY + '.no') return 'no';
  return 'unset';
}
export function permitted(headers, jar) {
  return readChoice(jar.get(CHOICE)?.value, requestedPrivacy(headers)) === 'yes';
}
export function setChoice(jar, value, protectedBrowser) {
  if (!['yes', 'no'].includes(value)) return false;
  const options = { path: '/', secure: true, httpOnly: true, sameSite: 'lax' };
  const choice = protectedBrowser ? 'no' : value;
  jar.set(CHOICE, POLICY + '.' + choice, { ...options, maxAge: lifetime });
  if (choice === 'no' && jar.get(ACTIVITY)) jar.set(ACTIVITY, '', { ...options, maxAge: 0 });
  return true;
}
