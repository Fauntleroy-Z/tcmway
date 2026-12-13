// The first request only needs the MP3 index for a cold seek. On slow relays,
// cancelling an open-ended response can leave the next range queued behind it.
const episode = new URL('ep26.mp3', self.location).href;
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

async function readRange(request) {
  const signal = request.signal;
  // Chromium may speculatively ask for the next block while applying
  // currentTime. Bound that read too, without chunking normal playback.
  const range = request.headers.get('Range');
  const block = range === 'bytes=0-' ? '0-65535' :
                range === 'bytes=65536-' ? '65536-131071' : null;
  if (block) {
    try {
      const part = await fetch(episode, {headers: {Range: 'bytes=' + block}, signal});
      if (part.status === 206 && part.headers.get('Content-Range')?.startsWith('bytes ' + block + '/')) return part;
      if (part.status === 200) return part;
      await part.body?.cancel();
    } catch (error) {
      if (signal.aborted) throw error;
    }
  }
  // Preserve native range requests and the original CDN cache key.
  return fetch(episode, {headers: request.headers, signal});
}

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.url === episode + '?seek' && request.method === 'GET' && request.destination === 'audio') {
    event.respondWith(readRange(request));
  }
});
