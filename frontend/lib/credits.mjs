// A page reference identifies a source. It never grants permission to display the image.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const source = /^https:\/\/www\.ufc\.com\/(?:event|athlete)\/[a-z0-9]+(?:-[a-z0-9]+)*\/?$/;
const valid = (value) => typeof value === 'string' && value.length <= 200 && source.test(value);

export function sourceFor(id, entry = {}, folder) {
  if (!/^[a-f0-9]{16}$/.test(id)) return null;
  if (valid(entry.source)) return entry.source;
  if (folder) {
    try {
      const ref = JSON.parse(readFileSync(join(folder, id + '.json'), 'utf8'));
      if (ref.fighter_id === id && valid(ref.source)) return ref.source;
    } catch {
      // A saved event card can still identify the source if a bio reference is missing.
    }
  }
  if (!/^ufc-[a-z0-9-]+$/.test(entry.photo_card || '')) return null;
  const link = 'https://www.ufc.com/event/' + entry.photo_card;
  return valid(link) ? link : null;
}

export function publicCredit(id, entry, folder) {
  const page = sourceFor(id, entry, folder);
  return page ? { photo: null, photoSource: page } : { photo: null };
}
