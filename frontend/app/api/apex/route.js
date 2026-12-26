import { apex, isLocal } from '../../../lib/apex.mjs';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export function GET(req) {
  if (!isLocal(req.headers)) return new Response(null, { status: 403 });
  try {
    const data = apex(new URL(req.url).searchParams);
    return Response.json(data ?? { message: 'Experiment unavailable. Refresh The Apex.' }, {
      status: data ? 200 : 400,
      headers: { 'Cache-Control': 'private, no-store' },
    });
  } catch {
    return Response.json(
      { message: 'The Apex cache is unavailable. Run the local pipeline build.' },
      { status: 503 },
    );
  }
}
