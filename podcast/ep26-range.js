// The first request only needs the MP3 index for a cold seek. On slow relays,
// cancelling an open-ended response can leave the next range queued behind it.
const episode = new URL('ep26.mp3', self.location).href;
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

async function readRange(request) {
  const signal = request.signal;
  if (request.headers.get('Range') === 'bytes=0-') {
    try {
      const part = await fetch(episode, {headers: {Range: 'bytes=0-65535'}, signal});
      if (part.status === 206 && /^bytes 0-65535\/\d+$/.test(part.headers.get('Content-Range'))) return part;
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
