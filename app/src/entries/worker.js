/* global Request */
// The site's Worker. Static assets serve every page as before; only three paths run code (wrangler.jsonc's
// run_worker_first): /mcp, where the public connector reads the same assets through the ASSETS binding,
// /visit, which records a page view, and /ask, which reads the home page's question for the browser.

import { createData } from '../connector/data.js';
import { handleHttp } from '../connector/server.js';
import { readQuestion } from '../utils/questionSearch.js';
import { recordVisit } from '../utils/visits.js';

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/mcp' || url.pathname === '/mcp/') {
      const data = createData(async (path) => {
        const response = await env.ASSETS.fetch(new Request(new URL(`/${path}`, url.origin)));
        return response.ok ? response.text() : null;
      });
      return handleHttp(request, data);
    }
    if (url.pathname === '/visit') return recordVisit(request, env.VISITS);
    if (url.pathname === '/ask') return readQuestion(request, env.AI);
    return env.ASSETS.fetch(request);
  },
};
