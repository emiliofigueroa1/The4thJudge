import { cookies, headers } from 'next/headers';
import { authorized, sessionName } from '../lib/developer.mjs';

// Every server entry point checks the same session, even when opened by direct URL.
export async function hasLabAccess(write = false) {
  const token = (await cookies()).get(sessionName)?.value;
  return Boolean(token) && authorized(await headers(), token, write);
}
