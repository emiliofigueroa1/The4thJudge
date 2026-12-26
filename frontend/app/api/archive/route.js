import { hasLabAccess } from '../../access';
import { archive, portrait } from '../../../lib/archive.mjs';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export async function GET(req) {
  const host = req.headers.get('host') || '';
  const site = req.headers.get('sec-fetch-site');
  if (
    !/^(localhost|127\.0\.0\.1)(:\d+)?$/.test(host) ||
    (site && !['none', 'same-origin'].includes(site)) ||
    (req.headers.get('origin') && req.headers.get('origin') !== 'http://' + host)
  )
    return new Response(null, { status: 403 });
  try {
    const p = new URL(req.url).searchParams;
    if (p.has('photo')) {
      const data = portrait(p.get('photo'));
      return data
        ? new Response(data, {
            headers: { 'Content-Type': 'image/png', 'Cache-Control': 'private, max-age=3600' },
          })
        : new Response(null, { status: 404 });
    }
    const data = archive(p, { research: p.has('id') && (await hasLabAccess()) });
    return Response.json(data ?? { message: 'No matching archive entry.' }, {
      status: data ? 200 : 404,
      headers: { 'Cache-Control': 'private, no-store', Vary: 'Cookie' },
    });
  } catch {
    return Response.json({ message: 'Local archive unavailable.' }, { status: 503 });
  }
}
