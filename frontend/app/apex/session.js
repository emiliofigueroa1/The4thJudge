'use server';
import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';
import { sessionName, lifetime, unlock } from '../../lib/developer.mjs';
import { isLocal } from '../../lib/apex.mjs';

export async function enterLab(previous, form) {
  const ticket = unlock(await headers(), form.get('key'));
  if (!ticket) return 'Could not unlock the lab. Use the current key from Developer Key.command.';
  (await cookies()).set(sessionName, ticket, {
    httpOnly: true,
    sameSite: 'strict',
    path: '/',
    maxAge: lifetime,
  });
  redirect('/apex');
}

export async function leaveLab() {
  if (!isLocal(await headers(), true)) return;
  (await cookies()).delete(sessionName);
  redirect('/');
}
