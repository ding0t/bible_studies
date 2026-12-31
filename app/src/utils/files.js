// The site's own data files, each fetched once a visit.
const AGAIN_MS = 600;

export function createFiles(site) {
  const cache = new Map();
  return (path) => {
    if (!cache.has(path)) {
      const url = new URL(`assets/${path}`, site);
      // fetch rejects only when the connection drops, which a phone's does; asking once more usually mends it.
      const again = () => new Promise((resolve) => setTimeout(resolve, AGAIN_MS)).then(() => fetch(url));
      const found = fetch(url).catch(again).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${path}: ${r.status}`))));
      // A failed fetch is tried again the next time it is asked for.
      found.catch(() => cache.delete(path));
      cache.set(path, found);
    }
    return cache.get(path);
  };
}
