// Generated into /library/return.js. No page, media or reader state goes into a cache.
// Only our exact shelf document and its explicit retry are eligible.
'use strict';
const shelf = __LIBRARY_SHELL__;
const policy = __LIBRARY_POLICY__;
const normalWait = 3500, retryWait = 12000;

function localShelf() {
  return new Response(shelf, {headers: {
    'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store',
    'Content-Security-Policy': policy, 'X-Content-Type-Options': 'nosniff',
    'X-Robots-Tag': 'noindex, nofollow', 'Referrer-Policy': 'no-referrer'
  }});
}

async function openShelf(request, budget) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), budget);
  try {
    const response = await fetch(request, {signal: controller.signal});
    // Never shadow an interstitial or a redirect with a successful-looking UI.
    if (response.redirected || response.headers.get('cf-mitigated') === 'challenge') return response;
    if ([500, 502, 503, 504, 520, 521, 522, 523, 524].includes(response.status)) return localShelf();
    // Respect ordinary HTTP errors, redirects and withdrawals. Do not cache any responses.
    if (response.status === 404 || response.status === 410) {
      await self.registration.unregister().catch(() => {});
      return response;
    }
    if (response.status !== 200 ||
        !response.headers.get('Content-Type')?.toLowerCase().startsWith('text/html')) return response;
    // Cover a stall after headers as well. A successful rollback can retire this worker.
    const html = await response.clone().text();
    if (!html.includes('<meta name="tcm-shelf-package"')) {
      await self.registration.unregister().catch(() => {});
    }
    return response;
  } catch (_) {
    return localShelf();
  } finally {
    clearTimeout(timer);
  }
}

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || request.mode !== 'navigate' || request.destination !== 'document' ||
      request.headers.has('range') || request.headers.has('authorization')) return;
  const url = new URL(request.url);
  const retry = url.pathname === '/library/' && url.search === '?retry=1';
  if (url.origin !== self.location.origin || (url.search && !retry) ||
      !['/library/', '/library/index.html'].includes(url.pathname)) return;
  event.respondWith(openShelf(request, retry ? retryWait : normalWait));
});
