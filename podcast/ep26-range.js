// The catalog and the episode 26 page register this script at different scopes.
const catalogScope = new URL('./', self.location).href;
const episode = new URL('ep26.mp3', self.location).href;
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

const KiB = 1024;
const indexBytes = 32 * KiB;
// One short-lived sizing hint per tab. Never retain media or persist progress.
// Losing the worker or seeking to a different offset simply restarts small.
const hints = new Map();

// The media element can wait for seconds between requests even on fast Wi-Fi.
// Prefer transfer time for this exact fetch; a missing timing is harmless.
function transferTime(prev, elapsed) {
  if (prev.fetchStart != null && typeof self.performance?.getEntriesByName === 'function') {
    const entries = self.performance.getEntriesByName(prev.url, 'resource');
    const last = entries[entries.length - 1];
    if (last && last.startTime >= prev.fetchStart && last.startTime - prev.fetchStart < 10 &&
        last.encodedBodySize === prev.length && last.duration > 0) return last.duration;
  }
  return elapsed;
}

function planRange(range, tab, url, now) {
  const match = /^bytes=(0|[1-9]\d{0,14})-(\d{0,15})$/.exec(range);
  if (!match) return;
  const start = Number(match[1]);
  // WebKit sends the last byte explicitly. Leave probes and short gap reads alone.
  const requested = match[2] ? Number(match[2]) - start + 1 : Infinity;
  if (requested < 1024 * KiB && start < 128 * KiB) return;
  let length = 128 * KiB;
  let freshSeek = start >= 128 * KiB;
  if (start === 0) length = indexBytes;
  else if (start === indexBytes || start === 64 * KiB) length = 64 * KiB;
  else {
    const prev = hints.get(tab);
    if (prev && prev.url === url && prev.next === start && now >= prev.at && now - prev.at < 30000) {
      freshSeek = false;
      const elapsed = transferTime(prev, now - prev.at);
      // On slow connections, keep the time occupied by one read short.
      length = prev.length;
      if (elapsed < 1200) length = Math.min(length * 2, 768 * KiB);
      if (elapsed > 2800) length = Math.max(length / 2, 64 * KiB);
    }
  }
  if (requested <= length) return; // Never expand an explicit range.
  return {start, length, freshSeek, next: start + length, at: now, url};
}

function rememberPart(tab, plan) {
  if (!tab) return;
  const previous = hints.get(tab);
  if (previous && previous.at > plan.at) return;
  hints.delete(tab);
  if (plan.start < 64 * KiB) return;
  if (hints.size >= 32) hints.delete(hints.keys().next().value);
  hints.set(tab, plan);
}

function validPart(headers, plan) {
  const match = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(headers.get('Content-Range') || '');
  if (!match) return false;
  const [start, end, total] = match.slice(1).map(Number);
  const size = headers.get('Content-Length');
  return Number.isSafeInteger(total) && start === plan.start && end >= start &&
    end === Math.min(plan.next, total) - 1 && (size === null || size === String(end - start + 1)) &&
    /^audio\/(?:mpeg|mp3)(?:;|$)/i.test(headers.get('Content-Type'));
}

// Let the decoder start with up to 48 KiB on a new seek, not one tiny
// packet. Return the original network response: reconstructing a 206 loses
// its URL and can cause the media engine to reject the seek. Never delay
// a normal sequential read. The seek response itself is capped at 128 KiB.
async function startStream(part, plan) {
  if (!plan.freshSeek || !part.body || typeof part.clone !== 'function') return part;
  let reader, timer;
  try {
    reader = part.clone().body.getReader();
    let bytes = 0;
    const release = () => { reader.cancel().catch(() => {}); };
    // A late, partial first block can start the decoder just before an
    // underrun. Give it one short grace period, ending as soon as 48 KiB
    // arrive. Keep the old deadline for stalled or already usable reads.
    timer = setTimeout(() => {
      if (bytes >= 4 * KiB && bytes < 32 * KiB) timer = setTimeout(release, 800);
      else release();
    }, 850);
    while (bytes < 48 * KiB) {
      const chunk = await reader.read();
      if (chunk.done) break;
      bytes += chunk.value.byteLength;
    }
  } catch {
    // Pre-reading is optional. Let the player handle the original response.
  } finally {
    clearTimeout(timer);
    // Awaiting tee cancellation can block until the player finishes its branch.
    if (reader) reader.cancel().catch(() => {});
  }
  return part;
}

async function readRange(request, plan, clientId, dedicated) {
  const {signal, credentials} = request;
  // The episode 26 page uses a local ?seek marker. Never forward it to the CDN.
  const original = () => dedicated ? fetch(episode, {headers: request.headers, signal, credentials}) : fetch(request);
  if (!plan) return original();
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
    plan.fetchStart = self.performance?.now?.();
    const part = await fetch(plan.url, {
      headers: {Range: 'bytes=' + plan.start + '-' + (plan.next - 1)}, signal, credentials, cache: 'no-store'
    });
    if (part.status !== 206) return part;
    if (validPart(part.headers, plan)) {
      rememberPart(clientId, plan);
      return startStream(part, plan);
    }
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
  const plan = !headers.has('Authorization') && !headers.has('If-Range') &&
    planRange(headers.get('Range'), clientId, dedicated ? episode : request.url, Date.now());
  if (dedicated || plan) event.respondWith(readRange(request, plan, clientId, dedicated));
});
