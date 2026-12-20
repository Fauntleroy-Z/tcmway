// Compatibility entry for older cached guide pages. All new pages load reader-events directly.
(() => {
  if (window.tcmReaderEventsReady || document.querySelector('script[src*="/js/reader-events.js"]')) return;
  const script = document.createElement('script');
  script.src = '/js/reader-events.js?v=20261220-r1';
  document.head.appendChild(script);
})();
