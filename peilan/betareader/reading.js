// Six fixed same-origin counters. State lasts only as long as this document.
(() => {
  'use strict';
  const root = '/peilan/betareader/';
  const chapter = document.querySelector('article');
  const next = document.getElementById('request-next');
  if (!chapter || !next || location.origin !== 'https://tcmway.net' ||
      location.pathname !== root || window !== top) return;

  function excluded() {
    try {
      const params = new URLSearchParams(location.search);
      return navigator.globalPrivacyControl || navigator.doNotTrack === '1' ||
        window.doNotTrack === '1' || window.__TCMWAY_QA__ ||
        location.hash === '#tcm-qa' || params.has('tcm_internal') ||
        params.has('ga4_live_test') ||
        localStorage.getItem('tcmway.analytics.off.v1') === '1' ||
        sessionStorage.getItem('tcmway.analytics.qa.v1') === '1';
    } catch (_) { return true; }
  }
  let stopped = excluded();
  if (stopped) return;
  const sent = new Set();
  const visible = () => document.visibilityState === 'visible' && !document.prerendering;
  function count(label) {
    if (stopped || sent.has(label) || !visible()) return;
    if (excluded()) { stopped = true; return; }
    sent.add(label);
    fetch(root + 'count/' + label + '.txt', {
      method: 'HEAD', mode: 'same-origin', credentials: 'omit', cache: 'no-store',
      referrerPolicy: 'no-referrer', redirect: 'error', keepalive: true
    }).catch(() => {}); // No retries. Reading and email always work without a counter.
  }

  // Anchor to actual words, so reflow, font size and the footer don't move the milestones.
  const walk = document.createTreeWalker(chapter, NodeFilter.SHOW_TEXT);
  const words = [];
  for (let node; (node = walk.nextNode());) {
    for (const match of node.data.matchAll(/\S+/gu)) words.push([node, match.index]);
  }
  if (words.length < 4) return;
  const marks = ['q25', 'q50', 'q75', 'end'].map((label, i) => {
    const [node, offset] = words[Math.ceil(words.length * (i + 1) / 4) - 1];
    const range = new Range();
    range.setStart(node, offset);
    range.setEnd(node, offset + 1);
    return {label, range, since: null};
  });
  let opened = null;
  let timer;
  function pause() {
    clearTimeout(timer);
    opened = null;
    for (const mark of marks) mark.since = null;
  }
  function check() {
    clearTimeout(timer);
    if (stopped || !visible()) { pause(); return; }
    const now = performance.now();
    if (opened === null) opened = now;
    let wait = Infinity;
    if (!sent.has('open')) {
      wait = 3000 - (now - opened);
      if (wait <= 0) { count('open'); wait = Infinity; }
    }
    const view = window.visualViewport;
    const topEdge = view ? view.offsetTop : 0;
    const bottomEdge = topEdge + (view ? view.height : innerHeight);
    const leftEdge = view ? view.offsetLeft : 0;
    const rightEdge = leftEdge + (view ? view.width : innerWidth);
    for (const mark of marks) {
      if (sent.has(mark.label)) continue;
      const box = mark.range.getBoundingClientRect();
      if (!box.height || !box.width || box.top < topEdge || box.bottom > bottomEdge ||
          box.left < leftEdge || box.right > rightEdge) {
        mark.since = null;
        continue;
      }
      if (mark.since === null) mark.since = now;
      const remaining = 1500 - (now - mark.since);
      if (remaining > 0) wait = Math.min(wait, remaining);
      else if (sent.has('open')) count(mark.label);
    }
    if (Number.isFinite(wait)) timer = setTimeout(check, Math.ceil(wait) + 5);
  }
  let scheduled = false;
  function schedule() {
    if (scheduled || stopped) return;
    scheduled = true;
    requestAnimationFrame(() => { scheduled = false; check(); });
  }
  window.addEventListener('storage', event => {
    if (event.key === 'tcmway.analytics.off.v1' && event.newValue === '1') {
      stopped = true;
      pause();
    }
  });
  window.addEventListener('pagehide', pause);
  window.addEventListener('pageshow', check);
  document.addEventListener('visibilitychange', check);
  document.addEventListener('prerenderingchange', check);
  for (const target of [window, window.visualViewport]) {
    if (!target) continue;
    target.addEventListener('scroll', schedule, {passive: true});
    target.addEventListener('resize', schedule);
  }
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(schedule).observe(chapter);
  next.addEventListener('click', event => {
    if (event.isTrusted && !event.defaultPrevented) count('next');
  });
  check();
})();
