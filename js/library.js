// A small opt-in library. The allowlist protects sensitive reading topics.
// Synchronous storage makes the last scroll position available during pagehide.
(() => {
  'use strict';
  const paths = new Map([['78', '/posts/78-major-snow.html'], ['80', '/posts/80-dongzhi.html']]);
  const key = id => 'tcmway.library.v1.' + id;
  const audioKey = 'tcmway.catalog.ep28.v1';
  const episodes = [
    {id: 28, duration: 1163, title: 'Major Snow'},
    {id: 29, duration: 1150, title: 'Dongzhi'}
  ];
  const guid = id => 'https://tcmway.net/podcast/ep' + id + '.mp3';
  const clock = t => Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0');
  const byId = id => document.getElementById(id);
  const onShelf = !!byId('shelf-status');
  const story = [...paths.keys()].find(id => paths.get(id) === location.pathname);
  if (!story && !onShelf) return;

  const unavailable = 'Storage unavailable. You can still read and listen.';
  const initial = id => ({id, stamp: Date.now(), version: '', section: '', point: '', percent: 0});
  const fingerprint = value => /^[a-z0-9]{0,10}$/.test(String(value)) && typeof value === 'string';
  function read(id) {
    const raw = localStorage.getItem(key(id));
    if (!raw) return null;
    let data;
    try { data = JSON.parse(raw); } catch (_) { return null; }
    if (!data || data.id !== id || !Number.isSafeInteger(data.stamp) ||
      !fingerprint(data.version) || !fingerprint(data.point) ||
      typeof data.section !== 'string' || !/^[a-z0-9-]{0,60}$/.test(data.section) ||
      !Number.isInteger(data.percent) || data.percent < 0 || data.percent > 100) return null;
    const {stamp, version, section, point, percent} = data;
    return {id, stamp, version, section, point, percent};
  }
  function audio() {
    let data;
    try { data = JSON.parse(localStorage.getItem(audioKey)); } catch (_) { return null; }
    const ep = episodes.find(e => guid(e.id) === data?.guid);
    if (!ep || !Number.isFinite(data.seconds) || data.seconds < 1 || data.seconds >= ep.duration - 1 ||
        !Number.isSafeInteger(data.updatedAt) || data.updatedAt <= 0) return null;
    return {guid: data.guid, seconds: data.seconds, updatedAt: data.updatedAt};
  }
  function clearAudio(id) {
    localStorage.removeItem(audioKey);
    try {
      for (const e of episodes) if (!id || id === e.id) sessionStorage.removeItem('tcmway.catalog.ep' + e.id);
    } catch (_) { /* optional */ }
    window.dispatchEvent(new Event('tcmway:audio-clear'));
  }
  function button(label, act) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.addEventListener('click', act);
    return b;
  }
  function toggle(id, saved) {
    if (saved) localStorage.removeItem(key(id));
    else localStorage.setItem(key(id), JSON.stringify(initial(id)));
  }

  function library() {
    let onlySaved = false;
    const status = byId('shelf-status');
    const cards = [...document.querySelectorAll('[data-story]')].map(el => {
      const id = el.dataset.story;
      const place = el.querySelector('.place');
      const link = el.querySelector('.pill');
      const mark = button('Save', () => {
        try {
          const saved = read(id);
          toggle(id, saved);
          render();
          status.textContent = saved ? 'Removed from this browser.' : 'Saved in this browser.';
          if (el.hidden) document.querySelector('[data-filter="saved"]').focus();
        } catch (_) { status.textContent = unavailable; }
      });
      const start = document.createElement('a');
      start.href = paths.get(id) + '#start-reading';
      start.className = 'start-story';
      start.textContent = 'Read from beginning';
      start.hidden = true;
      link.after(mark, start);
      const shortcut = document.querySelector('[data-continue="' + id + '"]');
      return {id, el, place, link, mark, start, shortcut, description: place.textContent};
    });
    const shortcuts = byId('resume-list');
    const filters = [...document.querySelectorAll('[data-filter]')];
    function render() {
      try {
        let n = 0;
        let continuing = false;
        for (const {id, el, place, link, mark, start, shortcut, description} of cards) {
          const data = read(id);
          const resume = data && data.point && data.percent > 0;
          if (data) n++;
          el.hidden = onlySaved && !data;
          mark.textContent = data ? 'Remove' : 'Save';
          mark.setAttribute('aria-label', mark.textContent + ' ' + el.querySelector('h2').textContent);
          link.textContent = resume ? 'Continue reading' : 'Read story';
          link.href = paths.get(id) + (resume ? '#resume-reading' : '');
          el.querySelector('h2 a').href = link.href;
          start.hidden = !resume;
          if (shortcut) {
            shortcut.hidden = !resume;
            shortcut.querySelector('.resume-percent').textContent = resume ? data.percent + '% saved' : '';
            if (resume) continuing = true;
          }
          place.textContent = resume ? data.percent + '% through the story' :
            data ? 'Saved in this browser' : description;
        }
        const ep = audio();
        const listen = byId('listen-next');
        listen.hidden = !ep;
        for (const {id, duration, title} of episodes) {
          const active = ep?.guid === guid(id);
          const card = byId('audio' + id);
          const link = card.querySelector('.pill');
          card.hidden = onlySaved && !active;
          card.querySelector('button').hidden = !active;
          card.querySelector('p').textContent = active
            ? 'Saved at ' + clock(ep.seconds) + ' of ' + clock(duration)
            : clock(duration) + ' · Save your listening position in the player.';
          link.textContent = active ? 'Continue listening' : 'Open player';
          link.setAttribute('aria-label', link.textContent + ', episode ' + id);
          if (active) {
            listen.href = link.href;
            listen.firstElementChild.textContent = 'Listen · ' + title;
            listen.lastElementChild.textContent = clock(ep.seconds);
            n++;
          }
        }
        shortcuts.hidden = !continuing && !ep;
        byId('count').textContent = n;
        byId('empty').hidden = !onlySaved || !!n;
        for (const f of filters) f.setAttribute('aria-pressed', String((f.dataset.filter === 'saved') === onlySaved));
      } catch (_) {
        status.textContent = unavailable;
        if (shortcuts) shortcuts.hidden = true;
        for (const {el,mark,start} of cards) { el.hidden = false; mark.hidden = start.hidden = true; }
        byId('filters').hidden = byId('manage').hidden = true;
      }
    }
    const dialog = byId('data-dialog');
    byId('filters').hidden = false;
    byId('manage').hidden = false;
    for (const f of filters) f.addEventListener('click', () => {
      status.textContent = '';
      onlySaved = f.dataset.filter === 'saved';
      render();
    });
    byId('browse').onclick = () => { filters[0].click(); filters[0].focus(); };
    for (const {id} of episodes) {
      const drop = byId('audio' + id).querySelector('button');
      drop.setAttribute('aria-label', 'Remove episode ' + id);
      drop.onclick = () => {
        try {
          if (audio()?.guid === guid(id)) {
            clearAudio(id);
            status.textContent = 'Episode ' + id + ' removed.';
          }
          render();
          filters[onlySaved ? 1 : 0].focus();
        } catch (_) { status.textContent = unavailable; }
      };
    }
    byId('manage').onclick = () => {
      byId('clear').textContent = 'Clear library';
      dialog.showModal();
    };
    byId('close').onclick = () => dialog.close();
    byId('clear').onclick = () => {
      const clear = byId('clear');
      if (clear.textContent !== 'Confirm clear') { clear.textContent = 'Confirm clear'; return; }
      dialog.close();
      try {
        for (const id of paths.keys()) localStorage.removeItem(key(id));
        clearAudio();
        render();
        status.textContent = 'Library cleared. Your winter chart and other preferences are unchanged.';
      } catch (_) { status.textContent = 'Could not finish clearing this browser.'; }
    };
    byId('export').onclick = () => {
      try {
        const data = {schema: 1, stories: [...paths.keys()].map(read).filter(Boolean), episode: audio()};
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:'application/json'}));
        a.download = 'tcmway-library.json';
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 2000);
      } catch (_) { dialog.close(); status.textContent = unavailable; }
    };
    window.addEventListener('storage', render);
    window.addEventListener('pageshow', render);
    render();
  }

  // A change detector, not a security boundary. Store no article text or free-form labels.
  function signature(text) {
    let v = 0;
    for (let i = 0; i < text.length; i++) v = Math.imul(v, 31) + text.charCodeAt(i) | 0;
    return (v >>> 0).toString(36);
  }
  function reader() {
    const body = document.querySelector('.season-main');
    if (!body || !document.querySelector('article .last-updated')) return;
    const elements = [...body.children].filter(n => n.matches('#story,p,h2[id],figure,img.comic-break,.faq-item,#clocks') &&
        !(n.matches('p') && n.querySelector('a[href="/"]')));
    const end = elements.findIndex(el => el.id === 'sources');
    if (end < 1) return;
    let section = 'story';
    const points = elements.slice(0,end + 1).map((el,i) => {
      if (el.matches('h2[id]')) section = el.id;
      const text = el.id === 'clocks' ? el.id : (el.textContent.trim() || el.getAttribute('src') || '');
      return {el, section, point:signature(section+'|'+text), percent:Math.round(i * 100 / end)};
    });
    const version = signature(points.map(p => p.point).join(','));
    const bar = document.createElement('div');
    bar.className = 'mark-tools';
    bar.setAttribute('data-reader-extra','');
    const note = document.createElement('span');
    note.className = 'mark-note';
    const shelf = document.createElement('a');
    shelf.href = '/library/';
    shelf.textContent = 'My library →';
    const meter = document.createElement('progress');
    meter.max = 100;
    meter.setAttribute('aria-label','Reading position');
    const mark = button('Save', () => {
      try {
        const old = read(story);
        toggle(story, old);
        refresh();
        if (!old && !temporary) remember(true);
      } catch (_) { failed(); }
    });
    const resume = button('Resume', restore);
    const adopt = button('Continue here', () => {
      if (!where()) return;
      temporary = false;
      clearHash();
      remember(true);
      refresh();
    });
    resume.hidden = adopt.hidden = true;
    bar.append(mark,resume,adopt,note,shelf,meter);
    document.querySelector('article .last-updated').after(bar);

    const initialHash = location.hash;
    let temporary = !!initialHash && !['#resume-reading','#start-reading'].includes(initialHash);
    let intentUntil = 0, moved = false, timer, current = null;
    let pending = null;
    const offset = () => bar.offsetHeight + 24;
    const match = data => data && data.version === version &&
      points.find(row => row.section === data.section && row.point === data.point);
    function clearHash() {
      try { history.replaceState(history.state, '', location.pathname + location.search); }
      catch (_) { /* A restricted history must not prevent reading. */ }
    }
    function failed() {
      current = null;
      mark.hidden = resume.hidden = adopt.hidden = true;
      note.textContent = 'Storage unavailable';
      note.style.maxWidth = 'none';
    }
    function refresh() {
      try {
        current = read(story);
        mark.textContent = current ? 'Saved ✓' : 'Save';
        mark.setAttribute('aria-pressed',String(!!current));
        mark.title = current ? 'Remove this story and its position' : 'Save this story and its reading position in this browser';
        updateControls();
      } catch (_) { failed(); }
    }
    function where() {
      const top = offset();
      // The sources heading is the last reading position; extras below it do not
      // count as reading. The FAQ remains part of the story when read in order.
      if (points[end].el.getBoundingClientRect().bottom < top - 3) return null;
      let row = points[0];
      for (const p of points) {
        if (p.el.getBoundingClientRect().top > top + 3) break;
        row = p;
      }
      return row;
    }
    function updateControls() {
      resume.hidden = !match(current) || current.percent === 0;
      resume.textContent = temporary ? 'Back to saved place' : 'Resume';
      adopt.hidden = !temporary || !current || !where();
      note.textContent = temporary && current ? 'Looking up · place kept' : !current ? 'In this browser' :
        current.point && !match(current) ? 'Story updated' : current.percent + '% saved';
      meter.value = current?.percent || 0;
      bar.classList.toggle('mark-lookup',temporary && !!current);
    }
    function stopTracking() {
      clearTimeout(timer);
      moved = false;
      intentUntil = 0;
    }
    function remember(explicit = false) {
      clearTimeout(timer);
      if (temporary || !current || (!explicit && !moved)) return;
      moved = false;
      const row = where();
      if (!row) return;
      const {section,point,percent} = row;
      if (!explicit && current.percent && points[0].el.getBoundingClientRect().top > offset() + 3) return;
      if (point === current.point && version === current.version) return;
      try {
        // Compare the whole previously observed record before writing, including
        // progress updated by another tab. Keep the v1 storage format.
        const saved = read(story);
        if (!saved || JSON.stringify(saved) !== JSON.stringify(current)) {
          stopTracking();
          refresh();
          return;
        }
        current = {id: story,stamp: saved.stamp,version,section,point,percent};
        localStorage.setItem(key(story),JSON.stringify(current));
        updateControls();
        resume.hidden = true;
      } catch (_) { failed(); }
    }
    // The fragment is the navigation request. An interrupted load must be able
    // to replay it without writing a second, stale bookmark to browser storage.
    function endJump(completed) {
      if (!pending) return;
      if (pending.manual) {
        try { history.scrollRestoration = 'auto'; } catch (_) {}
      }
      if (completed && pending.hash === location.hash && pending.hash) clearHash();
      pending = null;
    }
    function cancelJump() { endJump(true); }
    function restore() { position(false); }
    function position(start) {
      stopTracking();
      temporary = false;
      refresh();
      const target = start ? null : match(current);
      if (!target && !start) {
        clearHash();
        if (!current || !current.point) window.scrollTo(0, 0);
        if (!mark.hidden) note.textContent = current?.point ? 'Story updated' : 'No saved place';
        return;
      }

      // WebKit can restore a native scroll offset after pageshow, on top of
      // our jump. Own just this explicit fragment navigation, never Back.
      const jump = pending = {hash: location.hash, manual: false};
      if (jump.hash === '#resume-reading' || jump.hash === '#start-reading') {
        try {
          if (history.scrollRestoration === 'auto') {
            history.scrollRestoration = 'manual';
            jump.manual = true;
          }
        } catch (_) { /* Some private browsers restrict history. */ }
      }
      function align() {
        if (pending !== jump || location.hash !== jump.hash) return false;
        if (start) window.scrollTo(0, 0);
        else {
          // Measure the final toolbar, including wrapping on narrow screens.
          resume.hidden = true;
          const delta = target.el.getBoundingClientRect().top - offset();
          if (Math.abs(delta) > 1) window.scrollTo(0, Math.round(window.scrollY + delta));
        }
        return true;
      }
      if (target) {
        target.el.setAttribute('tabindex', '-1');
        target.el.focus({preventScroll:true});
      }
      // Deferred scripts already have the document. Do not wait for unrelated
      // images or audio. Recheck after native scroll restoration and late layout.
      align();
      function settle() {
        requestAnimationFrame(() => {
          if (!align()) return;
          requestAnimationFrame(() => {
            if (!align()) return;
            if (start) remember(true);
            cancelJump();
          });
        });
      }
      if (document.readyState === 'complete') settle();
      else window.addEventListener('load', settle, {once:true});
    }
    function lookup() {
      cancelJump();
      stopTracking();
      temporary = true;
      updateControls();
    }
    function arm() {
      if (!temporary) intentUntil = performance.now() + 2200;
    }
    refresh();
    if (initialHash === '#resume-reading' || initialHash === '#start-reading') {
      position(initialHash === '#start-reading');
    }
    // Once the reader takes over, late assets must never pull them back.
    for (const name of ['pointerdown','touchmove','wheel','click']) {
      window.addEventListener(name, cancelJump, {capture:true, passive:true});
    }
    document.addEventListener('click', event => {
      const link = event.target.closest?.('a[href]');
      if (link && link.origin === location.origin && link.pathname === location.pathname && link.hash &&
          !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
        remember();
        lookup();
      }
    }, true);
    window.addEventListener('hashchange', lookup);
    for (const name of ['touchmove','wheel']) window.addEventListener(name, arm, {passive:true});
    window.addEventListener('keydown', event => {
      if (['ArrowDown','ArrowUp','PageDown','PageUp','Home','End',' '].includes(event.key) &&
          !event.target.closest('button,a,input,select,textarea,[contenteditable]')) {
        cancelJump();
        arm();
      }
    });
    window.addEventListener('scroll', () => {
      if (temporary) {
        adopt.hidden = !current || !where();
        return;
      }
      if (performance.now() > intentUntil) return;
      moved = true;
      clearTimeout(timer);
      timer = setTimeout(() => remember(),120);
    },{passive:true});
    shelf.addEventListener('click', () => remember());
    window.addEventListener('pagehide', () => { endJump(false); remember(); stopTracking(); });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) { remember(); stopTracking(); }
    });
    window.addEventListener('pageshow', event => {
      if (event.persisted) stopTracking();
      refresh();
      if (pending && match(current)) resume.hidden = true;
    });
    window.addEventListener('storage', e => {
      if (!e.key || e.key === key(story)) { cancelJump(); stopTracking(); refresh(); }
    });
  }
  if (onShelf) library();
  else reader();
})();
