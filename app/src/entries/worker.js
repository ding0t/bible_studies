/* global Request */
// The site's Worker. Static assets serve every page as before; only two paths run code (wrangler.jsonc's
// run_worker_first): /mcp, where the public connector reads the same assets through the ASSETS binding,
// and /visit, which records a page view.

import { createData } from '../connector/data.js';
import { handleHttp } from '../connector/server.js';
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
    return env.ASSETS.fetch(request);
  },
};
