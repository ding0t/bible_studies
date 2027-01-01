/* global Response */
// The home page's question box. The Worker turns a question into the model's numbers (readQuestion) and the
// browser compares them with the studies' own (nearest), so the Worker stays far under the free plan's 10 ms.
// references/build/question_search.py --export writes the studies' numbers, with the same model.
import settings from './questionSearch.json' with { type: 'json' };

const SHOWN = 5;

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
    const reply = await ai.run(settings.cloudflareModel, {
      input: [settings.questionPrefix + question],
    });
    const numbers = reply.data[0].embedding.map((x) => Math.round(x * 1e4));
    return Response.json(numbers, { headers: { 'Cache-Control': 'no-store' } });
  } catch (error) {
    // The day's free allowance is spent, or the model is down or retired.
    console.error('question search:', error.code ?? error.name);
    return refuse(503);
  }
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
