/* global Response */
// The home page's question box. The Worker turns a question into the model's numbers (readQuestion) and the
// browser compares them with the studies' own (nearest), so the Worker stays far under the free plan's 10 ms.
// references/build/question_search.py --export writes the studies' numbers, with the same model.
import settings from './questionSearch.json' with { type: 'json' };

const SHOWN = 5;

export async function numbersOf(text, ai) {
  const reply = await ai.run(settings.cloudflareModel, { input: [settings.questionPrefix + text] });
  return reply.data[0].embedding.map((x) => Math.round(x * 1e4));
}

// A question can be private: it is never logged or stored, and it travels in the body because addresses are logged.
export async function readQuestion(request, ai) {
  const refuse = (status, headers) => new Response(null, { status, headers });
  if (request.method !== 'POST') return refuse(405, { Allow: 'POST' });
  if (request.headers.get('origin') !== new URL(request.url).origin) return refuse(403);
  if (Number(request.headers.get('content-length')) > 4 * settings.longestQuestion)
    return refuse(413);
  const question = (await request.text()).trim();
  if (!question || question.length > settings.longestQuestion) return refuse(400);
  try {
    return Response.json(await numbersOf(question, ai), { headers: { 'Cache-Control': 'no-store' } });
  } catch (error) {
    // The day's free allowance is spent, or the model is down or retired.
    console.error('question search:', error.code ?? error.name);
    return refuse(503);
  }
}

// The same for the connector, which works it out inside the Worker: every byte's share is worked out once and then looked up,
// a quarter of the work. `rows` has, for each row, 1 / the length of its numbers and its gain (meaning_search.py), then a third
// value this leaves alone.
export function nearnessFast(question, packed, rows) {
  const size = Math.hypot(...question);
  const wide = question.length / 2;
  const share = new Float32Array(wide * 256);
  for (let i = 0; i < wide; i += 1)
    for (let byte = 0; byte < 256; byte += 1)
      share[i * 256 + byte] =
        (((byte >> 4) - 8) * question[2 * i] + ((byte & 15) - 8) * question[2 * i + 1]) / size;
  const near = new Float32Array(rows.length / 3);
  for (let row = 0, at = 0; row < near.length; row += 1) {
    let dot = 0;
    // Eight at a time, because that halves the time and the free plan allows 10 ms in all.
    for (let i = 0; i < share.length; i += 2048, at += 8)
      dot +=
        share[i + packed[at]] +
        share[i + 256 + packed[at + 1]] +
        share[i + 512 + packed[at + 2]] +
        share[i + 768 + packed[at + 3]] +
        share[i + 1024 + packed[at + 4]] +
        share[i + 1280 + packed[at + 5]] +
        share[i + 1536 + packed[at + 6]] +
        share[i + 1792 + packed[at + 7]];
    near[row] = dot * rows[3 * row] + rows[3 * row + 1];
  }
  return near;
}

// How near each packed row is to the question, from -1 to 1. A row's numbers are two to a byte, each from -7 to 7.
export function* nearness(question, packed) {
  const size = Math.hypot(...question);
  for (let at = 0; at < packed.length; ) {
    let dot = 0;
    let own = 0;
    for (let i = 0; i < question.length; i += 2, at += 1) {
      const a = (packed[at] >> 4) - 8;
      const b = (packed[at] & 15) - 8;
      dot += a * question[i] + b * question[i + 1];
      own += a * a + b * b;
    }
    yield dot / (size * Math.sqrt(own));
  }
}

export function nearest(question, index, packed) {
  const best = new Map();
  const about = new Map(); // a study's first section is what it says it is about
  const rows = nearness(question, packed);
  for (const [study, heading, anchor] of index.sections) {
    const near = rows.next().value;
    if (!about.has(study)) about.set(study, near);
    if (near > (best.get(study)?.near ?? -1)) best.set(study, { near, heading, anchor });
  }
  const weight = settings.aboutWeight;
  for (const [study, part] of best)
    part.near = (1 - weight) * part.near + weight * about.get(study);
  return [...best]
    .filter(([, { near }]) => near >= settings.nothingNear)
    .sort(([, a], [, b]) => b.near - a.near)
    .slice(0, SHOWN)
    .map(([study, part]) => {
      const [url, title, about] = index.studies[study];
      return { url, title, about, ...part };
    });
}
