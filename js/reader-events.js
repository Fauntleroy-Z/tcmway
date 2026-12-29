/* Reader interactions. Only fixed labels and public numeric content IDs leave this module.
   No form values, query strings, titles, link URLs, audio text or persistent identifiers. */
(() => {
  'use strict';
  if (window.tcmReaderEventsReady) return;
  window.tcmReaderEventsReady = true;

  const seen = new Set();
  const articleId = path => /^\/posts\/((?:fn)?\d{1,4})-/.exec(path)?.[1];
  const article = articleId(location.pathname);
  const episodePage = /^\/podcast\/[^/]+\.html$/.test(location.pathname);
  const source = article ? 'article' : episodePage ? 'episode'
    : location.pathname === '/' ? 'home' : location.pathname.startsWith('/podcast/') ? 'podcast'
    : document.querySelector('[data-hub-cta]') ? 'hub' : 'site';
  const guides = new Map([
    ['/downloads/7-day-kitchen-pharmacy.pdf', 'kitchen_pharmacy'],
    ['/downloads/tcm-way-starter-reading-list.pdf', 'starter_reading_list']
  ]);

  // One event per document, action and distinct destination. No storage across visits.
  function record(name, fields = {}) {
    if (typeof window.gtag !== 'function') return;
    const key = name + JSON.stringify(fields);
    if (seen.has(key)) return;
    seen.add(key);
    try {
      window.gtag('event', name, {
        reader_surface: source,
        ...(article ? {article_id: article} : {}),
        ...fields
      });
    } catch { /* A blocked analytics provider must not affect reading or playback. */ }
  }

  // Only these fixed actions can leave the guide. No term, topic, answer or URL.
  for (const name of ['term_guide_open', 'term_guide_source', 'term_guide_passage', 'term_guide_episode']) {
    document.addEventListener(name, () => record(name));
  }

  function isLocal(link) {
    return link.origin === location.origin || link.origin === 'https://tcmway.net';
  }

  function offer(link) {
    if (!isLocal(link)) return;
    const path = link.pathname;
    // In-page anchors (including the skip link) inherit the page URL.
    if (path === location.pathname && link.hash !== '#subscribe') return;
    let id;
    if (/^\/kitchen-pharmacy\/(?:index\.html)?$/.test(path)) id = 'kitchen_pharmacy';
    else if (/^\/subscribe\/(?:index\.html)?$/.test(path) || link.hash === '#subscribe')
      id = link.matches('[data-hub-cta="starter_reading_list"], [data-cta="starter_reading_list"]') ? 'starter_reading_list' : 'subscribe';
    else if (path.startsWith('/lead-magnets/')) id = 'guide';
    else return;
    const position = link.closest('footer') ? 'footer' : link.hasAttribute('data-hub-cta') ? 'hub' : source;
    return {cta_id: id, cta_position: position};
  }

  function trackViews() {
    if (!('IntersectionObserver' in window)) return;
    const visible = new Set();
    function report() {
      if (document.hidden) return;
      for (const link of visible) {
        const fields = offer(link);
        if (fields) record('newsletter_cta_view', fields);
        observer.unobserve(link);
      }
      visible.clear();
    }
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (entry.isIntersecting && entry.intersectionRatio >= .5 && entry.boundingClientRect.width > 0) visible.add(entry.target);
        else visible.delete(entry.target);
      }
      report();
    }, {threshold: .5});
    for (const link of document.links) if (offer(link)) observer.observe(link);
    document.addEventListener('visibilitychange', report);
  }

  document.addEventListener('click', event => {
    const link = event.target.closest?.('a[href]');
    if (!link || link.closest('#tcm-phone-tabs')) return;
    const path = link.pathname;
    if (link.protocol === 'mailto:') {
      if (!path) record('share_click', {platform: 'email'});
      else if (path === 'ollie@tcmway.net') record('reader_reply_click');
      return;
    }
    if (!isLocal(link)) {
      if (/^(?:www\.)?(?:twitter|x)\.com$/.test(link.hostname) && path === '/intent/tweet')
        record('share_click', {platform: 'twitter'});
      if (/^(?:www\.)?reddit\.com$/.test(link.hostname) && path === '/submit')
        record('share_click', {platform: 'reddit'});
      return;
    }
    const fields = offer(link);
    const target = articleId(path);
    if (fields) record('newsletter_cta_click', fields);
    else if (guides.has(path)) record('lead_magnet_download', {guide_id: guides.get(path)});
    else if (target && (episodePage || source === 'podcast'))
      record('podcast_article_click', {target_article_id: target});
    else if (target && target !== article && (article || link.closest('[data-reader-next]'))) {
      const position = link.closest('.related-posts') ? 'related_posts'
        : link.closest('.post-nav, [data-reader-next]') ? 'next' : 'inline';
      record('related_article_click', {cta_position: position, target_article_id: target});
    } else if (article && path.startsWith('/podcast/') && !link.closest('header, footer')) {
      // The catalog also serves individual episode anchors. Never transmit the fragment.
      const targeted = /^\/podcast\/(?!index\.html$)[^/]+\.html$/.test(path) ||
        ((path === '/podcast/' || path === '/podcast/index.html') && /^#ep\d{1,4}$/.test(link.hash));
      record('article_podcast_click', {destination: targeted ? 'episode' : 'directory'});
    }
  });

  // Native validation precedes submit. Never infer a successful signup from a click or redirect.
  document.addEventListener('submit', event => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || form.method !== 'post') return;
    if (!/^https:\/\/buttondown\.(com|email)\/api\/emails\/embed-subscribe\/hsu\/?$/.test(form.action)) return;
    if (!form.matches(':valid')) return;
    const formId = location.pathname.startsWith('/subscribe/') ? 'starter_reading_list'
      : location.pathname.startsWith('/kitchen-pharmacy/') ? 'kitchen_pharmacy'
      : location.pathname.startsWith('/lead-magnets/') ? 'guide' : source;
    record('newsletter_submit_intent', {form_id: formId});
  }, true);

  document.addEventListener('tcm:read-aloud', () => {
    if (article) record('listen_tts_start', {cta_position: 'article_header'});
  });

  function trackReading(body) {
    // Proxy for reading: at least 30 visible article seconds and half the body reached.
    let visibleSince = null, elapsed = 0, halfway = false, timer;
    function check() {
      const now = performance.now();
      if (visibleSince !== null) elapsed += now - visibleSince;
      clearTimeout(timer);
      const bounds = body.getBoundingClientRect();
      const visible = !document.hidden && bounds.height > 0 && bounds.top < innerHeight && bounds.bottom > 0;
      visibleSince = visible ? now : null;
      if (!visible) return;
      if (bounds.top + bounds.height / 2 <= innerHeight) halfway = true;
      if (elapsed < 30000) timer = setTimeout(check, 30000 - elapsed);
      else if (halfway) {
        record('article_engaged_read');
        window.removeEventListener('scroll', check);
        window.removeEventListener('resize', check);
        document.removeEventListener('visibilitychange', check);
      }
    }
    window.addEventListener('scroll', check, {passive: true});
    window.addEventListener('resize', check);
    document.addEventListener('visibilitychange', check);
    check();
  }

  function trackAudio(player) {
    const file = player.getAttribute('src') || player.querySelector('source')?.getAttribute('src') || '';
    const episode = /(?:^|\/)ep(\d{1,4})\.mp3(?:[?#]|$)/i.exec(file)?.[1];
    if (!episode) return;
    const fields = {episode_id: episode};
    let resume = false, started = false, listening = 0, lastTime, lastTick;
    player.addEventListener('tcm:resume-request', () => { resume = true; });
    player.addEventListener('tcm:resume-cancel', () => { resume = false; });
    if (player.id === 'player') {
      document.getElementById('resume-playing')?.addEventListener('click', () => { resume = true; }, true);
      document.getElementById('start-again')?.addEventListener('click', () => { resume = false; });
      document.querySelectorAll('a[data-second]').forEach((link, index) => {
        link.addEventListener('click', event => {
          if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
          resume = false;
          record('podcast_chapter_click', {...fields, chapter_number: index + 1});
        });
      });
    }
    // Count playback, not a request to play. Buffering, native pause/play and seeking
    // must not create additional starts or turn an 08:41 seek into eight minutes listened.
    function tick() {
      if (player.paused || player.seeking || player.ended) return;
      const now = performance.now();
      const time = player.currentTime;
      if (resume && time >= 1) {
        record('podcast_resume', fields);
        resume = false;
        started = true;
      } else if (!started && !resume) {
        record('podcast_start', fields);
        started = true;
      }
      if (lastTick !== undefined && time > lastTime && player.playbackRate > 0) {
        listening += Math.min((now - lastTick) / 1000, (time - lastTime) / player.playbackRate);
        if (listening >= 60) record('podcast_60s', fields);
      }
      lastTime = time;
      lastTick = now;
    }
    function resetClock() { lastTick = undefined; }
    let playing = false;
    player.addEventListener('playing', () => { playing = true; tick(); });
    player.addEventListener('timeupdate', () => { if (playing) tick(); });
    for (const name of ['pause', 'waiting', 'ended', 'error']) {
      player.addEventListener(name, () => {
        playing = false;
        if (name !== 'waiting') resume = false;
        resetClock();
      });
    }
    player.addEventListener('seeking', resetClock);
    player.addEventListener('ratechange', resetClock);
  }

  function init() {
    trackViews();
    if (article) {
      const body = document.querySelector('.story-body') || document.querySelector('article');
      if (body) trackReading(body);
    }
    document.querySelectorAll('audio').forEach(trackAudio);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once: true});
  else init();
})();
