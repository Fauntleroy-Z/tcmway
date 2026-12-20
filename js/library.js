// A small opt-in library. The allowlist protects sensitive reading topics.
// Synchronous storage makes the last scroll position available during pagehide.
(() => {
  'use strict';
  const paths = new Map([['78', '/posts/78-major-snow.html'], ['80', '/posts/80-dongzhi.html']]);
  const key = id => 'tcmway.library.v1.' + id;
  const audioKey = 'tcmway.catalog.ep28.v1';
  const guid = 'https://tcmway.net/podcast/ep28.mp3';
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
    if (!data || data.guid !== guid || !Number.isFinite(data.seconds) ||
        data.seconds < 1 || data.seconds >= 1162 || !Number.isSafeInteger(data.updatedAt) || data.updatedAt <= 0) return null;
    return {guid, seconds: data.seconds, updatedAt: data.updatedAt};
  }
  function clearAudio() {
    localStorage.removeItem(audioKey);
    try { sessionStorage.removeItem('tcmway.catalog.ep28'); } catch (_) { /* optional */ }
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
      link.after(mark);
      return {id, el, place, link, mark, description: place.textContent};
    });
    const filters = [...document.querySelectorAll('[data-filter]')];
    function render() {
      try {
        let n = 0;
        for (const {id, el, place, link, mark, description} of cards) {
          const data = read(id);
          const resume = data && data.point && data.percent > 0;
          if (data) n++;
          el.hidden = onlySaved && !data;
          mark.textContent = data ? 'Remove' : 'Save';
          mark.setAttribute('aria-label', mark.textContent + ' ' + el.querySelector('h2').textContent);
          link.textContent = resume ? 'Continue reading' : 'Read story';
          link.href = paths.get(id) + (resume ? '#resume-reading' : '');
          place.textContent = resume ? data.percent + '% through the story' :
            data ? 'Saved in this browser' : description;
        }
        const ep = audio();
        byId('audio28').hidden = onlySaved && !ep;
        byId('drop-audio').hidden = !ep;
        byId('audio-place').textContent = ep ? 'Saved at ' +
          Math.floor(ep.seconds / 60) + ':' + String(Math.floor(ep.seconds % 60)).padStart(2, '0') +
          ' of 19:23' : '19:23  ·  Save your listening position in the player.';
        if (ep) n++;
        byId('count').textContent = n;
        byId('empty').hidden = !onlySaved || !!n;
        for (const f of filters) f.setAttribute('aria-pressed', String((f.dataset.filter === 'saved') === onlySaved));
      } catch (_) {
        status.textContent = unavailable;
        for (const {el,mark} of cards) { el.hidden = false; mark.hidden = true; }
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
    byId('drop-audio').onclick = () => {
      try { clearAudio(); render(); status.textContent = 'Episode 28 removed.'; }
      catch (_) { status.textContent = unavailable; }
    };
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
        if (!old) { moved = true; remember(); }
      } catch (_) { failed(); }
    });
    const resume = button('Resume', restore);
    resume.hidden = true;
    bar.append(mark,resume,note,shelf,meter);
    document.querySelector('article .last-updated').after(bar);
    let moved = false, timer, current = null;
    const offset = () => bar.offsetHeight + 24;
    const match = data => data && data.version === version &&
      points.find(row => row.section === data.section && row.point === data.point);
    function failed() {
      current = null; mark.hidden = resume.hidden = true;
      note.textContent = 'Storage unavailable';
      note.style.maxWidth = 'none';
    }
    function refresh() {
      try {
        const saved = read(story);
        current = saved;
        mark.textContent = saved ? 'Saved ✓' : 'Save';
        mark.setAttribute('aria-pressed',String(!!saved));
        mark.title = saved ? 'Remove this story and its position' : 'Save this story and its reading position in this browser';
        resume.hidden = !match(saved) || saved.percent === 0;
        note.textContent = !saved ? 'In this browser' : saved.point && !match(saved) ?
          'Story updated' : saved.percent + '% saved';
      } catch (_) { failed(); }
    }
    function where() {
      const top = offset();
      let row = points[0];
      for (const p of points) {
        if (p.el.getBoundingClientRect().top > top + 3) break;
        row = p;
      }
      meter.value = row.percent;
      return row;
    }
    function remember() {
      clearTimeout(timer);
      const {section,point,percent} = where();
      if (!moved || !current || (point === current.point && version === current.version)) return;
      // Scrolling through the cover to reach Resume must not erase the bookmark.
      if (current.percent && points[0].el.getBoundingClientRect().top > offset() + 3) return;
      moved = false;
      try {
        // Discard stale writes after another tab has removed the bookmark.
        const saved = read(story);
        if (!saved || saved.stamp !== current.stamp) { refresh(); return; }
        current = {id: story,stamp: saved.stamp,version,section,point,percent};
        localStorage.setItem(key(story),JSON.stringify(current));
        note.textContent = percent + '% saved';
        resume.hidden = true;
      } catch (_) { failed(); }
    }
    function restore() {
      refresh();
      const target = match(current);
      if (!target) {
        window.scrollTo(0,0);
        note.textContent = current ? 'Story updated' : 'No saved place';
        return;
      }
      moved = false;
      const el = target.el;
      el.setAttribute('tabindex', '-1');
      el.focus({preventScroll:true});
      window.scrollBy(0,el.getBoundingClientRect().top - offset());
      resume.hidden = true;
      where();
    }
    refresh();
    where();
    if (location.hash === '#resume-reading') {
      history.replaceState(history.state,'',location.pathname + location.search);
      window.addEventListener('load', () => requestAnimationFrame(restore), {once:true});
    }
    window.addEventListener('scroll', () => {
      moved = true;
      clearTimeout(timer);
      timer = setTimeout(remember,120);
    },{passive:true});
    shelf.addEventListener('click', remember);
    window.addEventListener('pagehide',remember);
    document.addEventListener('visibilitychange', () => { if (document.hidden) remember(); });
    window.addEventListener('pageshow',refresh);
    window.addEventListener('storage', e => {
      if (!e.key || e.key === key(story)) { moved = false; refresh(); }
    });
  }
  if (onShelf) library();
  else reader();
})();
