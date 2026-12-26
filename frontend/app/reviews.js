'use server';
import { hasLabAccess } from './access';
import { recordReview } from '../lib/apex.mjs';
export async function saveLocalReview(input) {
  if (!(await hasLabAccess(true))) return false;
  try {
    return recordReview(input);
  } catch {
    return false;
  }
}
