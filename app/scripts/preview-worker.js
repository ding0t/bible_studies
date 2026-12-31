/* global Buffer, Request, Response, Headers */
// Tries the site's Worker on this machine: its own code, the pages from `mkdocs serve`, and LM Studio standing in for
// Cloudflare's model. Nothing leaves the machine.
//   node scripts/preview-worker.js [port]      # then open http://127.0.0.1:8788/
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import worker from '../dist/worker.js';

const PAGES = 'http://127.0.0.1:8766';
const PORT = Number(process.argv[2] ?? 8788);
const settings = JSON.parse(
  readFileSync(new URL('../src/utils/questionSearch.json', import.meta.url))
);

const env = {
  ASSETS: {
    fetch: async (request) => {
      const { pathname, search } = new URL(request.url);
      const reply = await fetch(PAGES + pathname + search, { redirect: 'manual' });
      const headers = new Headers(reply.headers);
      for (const name of ['content-encoding', 'content-length', 'transfer-encoding', 'connection'])
        headers.delete(name);
      return new Response(reply.body, { status: reply.status, headers });
    },
  },
  AI: {
    run: async (_, { input }) => {
      const reply = await fetch('http://127.0.0.1:1234/v1/embeddings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: settings.localModel, input }),
      });
      return reply.json();
    },
  },
};

createServer(async (incoming, outgoing) => {
  const body = [];
  for await (const part of incoming) body.push(part);
  const request = new Request(`http://${incoming.headers.host}${incoming.url}`, {
    method: incoming.method,
    headers: Object.entries(incoming.headers).filter(
      ([name]) => !['connection', 'host'].includes(name)
    ),
    body: body.length ? Buffer.concat(body) : undefined,
  });
  const reply = await worker
    .fetch(request, env)
    .catch(() => new Response('mkdocs serve is not running', { status: 502 }));
  outgoing.writeHead(reply.status, Object.fromEntries(reply.headers));
  outgoing.end(Buffer.from(await reply.arrayBuffer()));
}).listen(PORT, '127.0.0.1', () => console.log(`http://127.0.0.1:${PORT}/`));
