'use server';
import { headers } from 'next/headers';
import { isLocal, recordReview } from '../lib/apex.mjs';
export async function saveLocalReview(input) {
  if (!isLocal(await headers(), true)) return false;
  try {
    return recordReview(input);
  } catch {
    return false;
  }
}
