/* global Request */
// The site's Worker. Static assets serve every page as before; only three paths run code (wrangler.jsonc's
// run_worker_first): /mcp, where the public connector reads the same assets through the ASSETS binding,
// /visit, which records a page view, and /ask, which reads the home page's question for the browser.

import { createData } from '../connector/data.js';
import { handleHttp } from '../connector/server.js';
import { numbersOf, readQuestion } from '../utils/questionSearch.js';
import { recordVisit } from '../utils/visits.js';

// The files words_by_meaning reads, kept from one request to the next: reading 4.6 MB again each time costs computing time.
// A new version of the site starts with none. Only what has arrived is kept, since a request can't wait on another's reading.
const kept = new Map();

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/mcp' || url.pathname === '/mcp/') {
      const asset = (path) => env.ASSETS.fetch(new Request(new URL(`/${path}`, url.origin)));
      const data = createData(
        async (path) => {
          const response = await asset(path);
          return response.ok ? response.text() : null;
        },
        {
          fetchBytes: async (path) => {
            if (!kept.has(path)) {
              const response = await asset(path);
              if (!response.ok) throw new Error(`${path}: ${response.status}`);
              kept.set(path, await response.arrayBuffer());
            }
            return kept.get(path);
          },
          numbersOf: (phrase) => numbersOf(phrase, env.AI),
        }
      );
      return handleHttp(request, data);
    }
    if (url.pathname === '/visit') return recordVisit(request, env.VISITS);
    if (url.pathname === '/ask') return readQuestion(request, env.AI);
    return env.ASSETS.fetch(request);
  },
};
