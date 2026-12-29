import { topReplays } from '../../../lib/top-fights.mjs';
export const dynamic = 'force-dynamic';
export function GET(req) {
  const host = req.headers.get('host') || '';
  const origin = process.env.JUDGE_PUBLIC_ORIGIN;
  const trusted = origin
    ? origin === 'https://' + host
    : /^(localhost|127[.]0[.]0[.]1)(:\d+)?$/.test(host);
  if (!trusted || req.headers.get('sec-fetch-site') === 'cross-site')
    return new Response(null, { status: 403 });
  try {
    return Response.json(topReplays(), { headers: { 'Cache-Control': 'private, no-store' } });
  } catch {
    return Response.json([], { status: 503, headers: { 'Cache-Control': 'no-store' } });
  }
}
