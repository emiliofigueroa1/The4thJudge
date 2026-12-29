import { cookies } from 'next/headers';
import { CHOICE, readChoice, requestedPrivacy, setChoice } from '../../../lib/consent.mjs';
export const dynamic = 'force-dynamic';

function sameSite(req, write = false) {
  const host = process.env.JUDGE_PUBLIC_ORIGIN;
  const site = req.headers.get('sec-fetch-site');
  const origin = req.headers.get('origin');
  return (
    host &&
    host === 'https://' + req.headers.get('host') &&
    (write
      ? site === 'same-origin' && origin === host
      : (!site || site === 'same-origin' || site === 'none') && (!origin || origin === host))
  );
}
const answer = (choice, status = 200) =>
  Response.json(
    { choice },
    {
      status,
      headers: { 'Cache-Control': 'private, no-store', Vary: 'Cookie, DNT, Sec-GPC' },
    },
  );
export async function GET(req) {
  if (!sameSite(req)) return answer(null, 403);
  const jar = await cookies();
  return answer(readChoice(jar.get(CHOICE)?.value, requestedPrivacy(req.headers)));
}
export async function POST(req) {
  if (!sameSite(req, true)) return answer(null, 403);
  // A two-value header avoids processing user-provided bodies and precludes cross-site forms.
  if (Number(req.headers.get('content-length')) > 0) return answer(null, 400);
  const jar = await cookies();
  const blocked = requestedPrivacy(req.headers);
  if (!setChoice(jar, req.headers.get('X-Fourth-Analytics'), blocked)) return answer(null, 400);
  return answer(readChoice(jar.get(CHOICE)?.value, blocked));
}
