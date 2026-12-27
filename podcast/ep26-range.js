// The catalog and the episode 26 page register the same script at different
// scopes. A visit to either page must leave the other player usable.
const catalogScope = new URL('./', self.location).href;
const episode = new URL('ep26.mp3', self.location).href;
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

// Only bound the MP3 index and the next speculative read. Otherwise a slow
// relay can keep an abandoned full-file response ahead of the actual seek.
// WebKit names the final byte, Chromium often leaves it open. Pass through
// two-byte probes, short reads, target offsets and ongoing playback.
function initialBlock(range) {
  const match = /^bytes=(0|65536)-([0-9]*)$/.exec(range);
  if (!match || (match[2] && Number(match[2]) < 1048575)) return;
  return match[1] === '0' ? '0-65535' : '65536-131071';
}

function validPart(headers, block) {
  const expected = 'bytes ' + block + '/';
  const returned = headers.get('Content-Range') || '';
  const size = returned.slice(expected.length);
  const length = headers.get('Content-Length');
  return returned.startsWith(expected) && /^\d+$/.test(size) && Number(size) > Number(block.split('-')[1]) &&
    (length === null || length === '65536') && /^audio\/(?:mpeg|mp3)(?:;|$)/i.test(headers.get('Content-Type'));
}

async function readRange(request, block, clientId, dedicated) {
  const {signal, credentials} = request;
  // The dedicated player's existing ?seek marker never goes to the CDN.
  const original = () => dedicated ? fetch(episode, {headers: request.headers, signal, credentials}) : fetch(request);
  if (!block) return original();
  try {
    if (!dedicated) {
      const client = await self.clients.get(clientId);
      if (!client) return original();
      const page = new URL(client.url);
      const listing = self.registration.scope === catalogScope &&
        ['/podcast/', '/podcast/index.html'].includes(page.pathname);
      // WebKit follows the probe's final URL, dropping ?seek on the next read.
      const story = request.url === episode && page.pathname === '/podcast/three-days-four-stories.html';
      if (page.origin !== self.location.origin || !(listing || story)) return original();
    }
    // A stalled first read must not hold the browser cache lock on retry.
    const part = await fetch(dedicated ? episode : request.url, {
      headers: {Range: 'bytes=' + block}, signal, credentials, cache: 'no-store'
    });
    // Pass through servers that ignore Range and do not retry HTTP errors.
    if (part.status !== 206 || validPart(part.headers, block)) return part;
    await part.body?.cancel();
  } catch (error) {
    if (signal.aborted) throw error;
  }
  return original();
}

self.addEventListener('fetch', event => {
  const {request, clientId} = event;
  if (request.method !== 'GET' || request.destination !== 'audio') return;
  const dedicated = request.url === episode + '?seek';
  if (!dedicated) {
    if (!clientId) return;
    const url = new URL(request.url);
    if (url.origin !== self.location.origin || !/^\/podcast\/ep[0-9]{2,4}\.mp3$/.test(url.pathname) ||
        (url.search && !/^\?v=\d+$/.test(url.search))) return;
  }
  const headers = request.headers;
  const block = !headers.has('Authorization') && !headers.has('If-Range') && initialBlock(headers.get('Range'));
  if (dedicated || block) event.respondWith(readRange(request, block, clientId, dedicated));
});
