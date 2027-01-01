// The Dictionary's search by meaning: a phrase in the reader's own words against every sense of every word. The
// Worker's /ask turns the phrase into numbers and keeps nothing (questionSearch.js); references/build/meaning_search.py
// wrote the senses' numbers, with the same model.
import { nearness } from './questionSearch.js';
import settings from './questionSearch.json' with { type: 'json' };

export const LONGEST = settings.longestQuestion;

// Each word once, by the sense nearest the phrase. `english` is that sense, or "" where the word's own meaning says it.
export function closest(numbers, index, packed) {
  const best = new Map();
  const rows = nearness(numbers.slice(0, index.size), packed);
  for (const [id, english, gain] of index.senses) {
    const near = rows.next().value + gain;
    if (near >= index.nothingNear && near > (best.get(id)?.near ?? -1)) best.set(id, { id, english, near });
  }
  return [...best.values()].sort((a, b) => b.near - a.near);
}

let senses;
function load(site) {
  const get = (name) => fetch(new URL(`assets/ask/${name}`, site)).then((r) => (r.ok ? r : Promise.reject(new Error(`${name}: ${r.status}`))));
  senses ??= Promise.all([get('words.json').then((r) => r.json()), get('words.bin').then((r) => r.arrayBuffer())])
    .catch((error) => { senses = undefined; throw error; });
  return senses;
}

export async function byMeaning(phrase, site) {
  const asked = fetch('/ask', { method: 'POST', body: phrase }).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`ask: ${r.status}`))));
  const [numbers, [index, packed]] = await Promise.all([asked, load(site)]);
  return closest(numbers, index, new Uint8Array(packed));
}
