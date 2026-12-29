// Only an explicit choice on a winter episode can claim the single library slot.
// Read existing episode metadata without preloading any MP3s.
(() => {
  const durableKey = 'tcmway.catalog.ep28.v1';
  // Keep the original storage key and shape so episode 28 needs no migration.
  const allowed = new Map([28, 29].map(n => ['https://tcmway.net/podcast/ep' + n + '.mp3', n]));
  const dialog = document.getElementById('change-episode');
  const durations = new Map();
  for (const script of document.querySelectorAll('script[type="application/ld+json"]')) {
    try {
      for (const item of [].concat(JSON.parse(script.textContent))) {
        const parts = /^PT(\d+)M(\d+)S$/.exec(item.duration);
        if (item['@type'] === 'PodcastEpisode' && parts)
          durations.set(item.url, Number(parts[1]) * 60 + Number(parts[2]));
      }
    } catch { /* Unusable metadata never disables native playback. */ }
  }

  for (const card of document.querySelectorAll('.episode[id]')) {
    const audio = card.querySelector('audio');
    const src = audio?.querySelector('source')?.getAttribute('src')?.split('?')[0];
    if (!/^ep\d+$/.test(card.id) || src !== card.id + '.mp3') continue;
    const guid = 'https://tcmway.net/podcast/' + src;
    const duration = durations.get(guid);
    if (duration) setup(card, audio, guid, duration);
  }

  function setup(card, audio, guid, duration) {
    const key = 'tcmway.catalog.' + card.id;
    const eligible = allowed.has(guid);
    const valid = t => Number.isFinite(t) && t >= 1 && t < duration - 1;
    const stamp = t => [Math.floor(t / 60), Math.floor(t % 60)]
      .map(n => String(n).padStart(2, '0')).join(':');
    const group = document.createElement('div');
    group.className = 'catalog-progress';
    function button(action, text) {
      const element = document.createElement('button');
      element.type = 'button';
      element.className = 'catalog-' + action;
      element.textContent = text;
      element.setAttribute('aria-label', text + ', episode ' + card.id.slice(2));
      group.append(element);
      return element;
    }
    const resume = button('resume', 'Resume');
    const save = eligible && button('save', 'Save in this browser');
    const clear = button('clear', 'Clear progress');
    const status = document.createElement('span');
    status.className = 'catalog-status';
    status.setAttribute('role', 'status');
    if (eligible) {
      const library = document.createElement('a');
      library.href = '/library/';
      library.textContent = 'My library →';
      group.append(library);
    }
    group.append(status);
    audio.after(group);

    let saved = 0, durable = false, played = false, storageFailed = false;
    let expected = '', pendingPlay = false;
    let attempt = null, lastCheckpoint = 0;
    function readSlot() {
      if (!eligible) return null;
      try {
        const item = JSON.parse(localStorage.getItem(durableKey));
        if (allowed.has(item?.guid) && Number.isFinite(item.seconds) && item.seconds >= 1 &&
            item.seconds < durations.get(item.guid) - 1 && Number.isSafeInteger(item.updatedAt) && item.updatedAt > 0)
          return item;
      } catch { /* Missing or blocked browser storage. */ }
      return null;
    }
    function readDevice() {
      const item = readSlot();
      return item?.guid === guid ? item : null;
    }

    const identity = item => item ? JSON.stringify([item.guid,item.seconds,item.updatedAt]) : '';
    function writeDevice(seconds, previous) {
      const item = {guid, seconds, updatedAt: Math.max(Date.now(), (previous?.updatedAt || 0) + 1)};
      localStorage.setItem(durableKey, JSON.stringify(item));
      expected = identity(item);
    }

    function render(message) {
      group.hidden = !eligible && !saved && !message;
      resume.hidden = !saved || (!attempt && !audio.paused);
      resume.textContent = attempt ? 'Cancel' : 'Resume at ' + stamp(saved);
      resume.setAttribute('aria-label', resume.textContent + ', episode ' + card.id.slice(2));
      clear.hidden = !saved;
      if (save) {
        save.hidden = durable;
        save.disabled = !!attempt || (!saved && !(played && valid(audio.currentTime)));
      }
      if (attempt) {
        status.textContent = attempt.slow ? 'Still loading. Cancel to retry at ' + stamp(saved) + '.'
          : 'Resuming at ' + stamp(saved) + '…';
        return;
      }
      status.textContent = message || (durable ? 'Saved to My library in this browser.'
        : storageFailed ? 'Storage is unavailable. You can still use the player.'
        : eligible ? 'Save one episode to My library on this device. Otherwise your place stays in this tab.'
        : 'Saved in this tab only.');
    }

    function restore() {
      const item = readDevice();
      expected = identity(item);
      durable = !!item;
      saved = item?.seconds || 0;
      try {
        const tab = Number(sessionStorage.getItem(key));
        if (!durable && valid(tab)) saved = tab;
      } catch { storageFailed = true; }
      render();
    }

    function finishAttempt(cancel) {
      if (!attempt) return;
      clearTimeout(attempt.timer);
      attempt = null;
      if (cancel) {
        pendingPlay = played = false;
        audio.dispatchEvent(new Event('tcm:resume-cancel'));
        if (!audio.paused) audio.pause();
        if (!audio.ended && audio.networkState === audio.NETWORK_LOADING) audio.load();
      }
    }

    function forget(removeDevice) {
      finishAttempt(true);
      played = pendingPlay = false;
      try {
        if (eligible && removeDevice) localStorage.removeItem(durableKey);
        sessionStorage.removeItem(key);
      } catch {
        render('Could not clear all progress. Check your browser settings.');
        return;
      }
      saved = 0;
      expected = '';
      durable = false;
      render('Progress cleared.');
    }

    function syncDevice() {
      const item = readDevice();
      if (identity(item) === expected) return true;
      finishAttempt(true);
      // Invalidate an older playback session before any pause, exit or end
      // handler can replace the new device position.
      played = pendingPlay = false;
      if (!item && durable) forget(false);
      else {
        try { sessionStorage.removeItem(key); } catch { /* Optional tab storage. */ }
        restore();
      }
      return false;
    }

    function chooseEpisode(previous) {
      const old = allowed.get(previous.guid);
      const next = allowed.get(guid);
      const text = 'Episode ' + old + ' is saved at ' + stamp(previous.seconds) +
        '. Saving episode ' + next + ' will replace it on this device.';
      const replace = () => {
        // Another tab may have updated or cleared the original during the prompt.
        if (identity(readSlot()) !== identity(previous)) {
          syncDevice();
          render('Your library changed. Check it before saving again.');
          return;
        }
        remember(true, previous);
      };
      if (!dialog?.showModal) {
        if (window.confirm(text)) replace();
        return;
      }
      dialog.querySelector('p').textContent = text;
      dialog.querySelector('.catalog-keep').textContent = 'Keep episode ' + old;
      dialog.querySelector('.catalog-replace').textContent = 'Save episode ' + next;
      dialog.returnValue = '';
      dialog.onclose = () => {
        dialog.onclose = null;
        if (dialog.returnValue === 'replace') replace();
      };
      dialog.showModal();
    }

    function remember(explicit = false, approved = null) {
      confirmProgress();
      if (!explicit && (!played || audio.seeking || audio.error)) return;
      if (eligible && !syncDevice()) return;
      const seconds = explicit && !played ? saved : audio.currentTime;
      if (!valid(seconds)) {
        if (seconds >= duration - 1) forget(durable);
        else render();
        return;
      }
      try {
        if (eligible && (durable || explicit)) {
          const previous = readSlot();
          if (previous && previous.guid !== guid && identity(previous) !== identity(approved)) {
            if (explicit) chooseEpisode(previous);
            return;
          }
          writeDevice(seconds, previous);
          lastCheckpoint = performance.now();
          if (previous && previous.guid !== guid)
            window.dispatchEvent(new Event('tcmway:audio-change'));
          durable = true;
          saved = seconds;
          try { sessionStorage.removeItem(key); } catch { /* Device save succeeded. */ }
        } else {
          sessionStorage.setItem(key, String(seconds));
          saved = seconds;
        }
        render();
      } catch {
        storageFailed = true;
        if (!durable) saved = seconds; // Keep an in-memory place when both stores are blocked.
        render('Could not save your new position. The player still works.');
      }
    }

    function unavailable() {
      finishAttempt(true);
      render(saved ? 'Playback stopped. Try again at ' + stamp(saved) + '.' : 'Try the audio player again.');
    }

    resume.addEventListener('click', () => {
      if (attempt) {
        finishAttempt(true);
        render('Your place is still at ' + stamp(saved) + '.');
        return;
      }
      if (eligible && !syncDevice()) return;
      if (!saved) return;
      const current = attempt = {slow: false};
      current.timer = setTimeout(() => {
        if (attempt !== current) return;
        current.slow = true;
        render();
      }, 6000);
      render();
      try {
        // Start in the click handler, including on iOS. Never wait for a worker,
        // autoplay on entry, or replace a stored position on a failed start.
        // Some engines restart a partial metadata request when Cancel calls
        // load(). A retry must not attach to that same stalled request.
        const incomplete = audio.readyState === audio.HAVE_NOTHING && audio.networkState === audio.NETWORK_LOADING;
        if (incomplete || audio.error || audio.ended || audio.networkState === audio.NETWORK_NO_SOURCE) audio.load();
        audio.currentTime = saved;
        audio.dispatchEvent(new Event('tcm:resume-request'));
        audio.play().catch(() => { if (attempt === current) unavailable(); });
      } catch { unavailable(); }
    });
    // A failed <source> need not set audio.error or reject play().
    audio.addEventListener('error', () => { if (attempt) unavailable(); }, true);
    clear.addEventListener('click', () => {
      if (!eligible || syncDevice()) forget(durable);
    });
    if (save) {
      save.addEventListener('click', () => remember(true));
      audio.addEventListener('timeupdate', () => {
        if (!attempt && save.disabled && played && valid(audio.currentTime)) save.disabled = false;
      });
      window.addEventListener('storage', event => {
        if (event.key !== durableKey && event.key !== null) return;
        syncDevice();
      });
      window.addEventListener('tcmway:audio-clear', () => forget(false));
      window.addEventListener('tcmway:audio-change', syncDevice);
    }
    audio.addEventListener('play', () => {
      if (audio.paused) return; // A queued event may belong to a player already paused.
      // Stop another native player in the directory, without preloading audio.
      for (const other of document.querySelectorAll('.episode audio')) {
        if (other !== audio && !other.paused) other.pause();
      }
      if (eligible && !syncDevice()) return;
      pendingPlay = true;
    });
    function started() {
      if (eligible && !syncDevice()) return;
      finishAttempt(false);
      if (pendingPlay) {
        // Claim the device bookmark only after a successful start.
        try {
          if (durable) writeDevice(saved, readDevice());
        } catch { storageFailed = true; }
        lastCheckpoint = performance.now();
        played = true;
        pendingPlay = false;
      }
      render();
    }
    // WebKit may signal 'playing' before the requested bytes arrive. Keep
    // Cancel available until the media clock actually advances.
    function confirmProgress() {
      if (attempt && Number.isFinite(attempt.from) && !audio.seeking && !audio.error &&
          audio.currentTime > attempt.from + 0.04) started();
    }
    audio.addEventListener('playing', () => {
      if (audio.paused) return;
      if (attempt) attempt.from = audio.currentTime;
      else started();
    });
    audio.addEventListener('timeupdate', () => {
      confirmProgress();
      // A mobile process can be reclaimed without a pause or pagehide event.
      // Checkpoint only an opted-in, advancing player, never a pending seek.
      if (durable && played && !attempt && !audio.paused && !audio.seeking &&
          !audio.error && audio.readyState >= 2 && audio.currentTime < duration - 2 &&
          Math.abs(audio.currentTime - saved) >= 1 && performance.now() - lastCheckpoint >= 10000) {
        lastCheckpoint = performance.now();
        remember();
      }
    });
    audio.addEventListener('pause', () => {
      if (!audio.paused || audio.ended) return;
      confirmProgress();
      if (!attempt && !pendingPlay && !played) {
        if (saved && resume.hidden) render(); // Updated by a different tab.
        return;
      }
      finishAttempt(true);
      if (played && !audio.seeking && !audio.error) remember();
      else render();
      played = pendingPlay = false;
    });
    audio.addEventListener('ended', () => {
      if ((!played && !attempt) || !audio.ended || (eligible && !syncDevice())) return;
      // A media interruption can also signal ended with a truncated duration.
      // The catalog's verified seconds are independent of that transient value.
      if (audio.currentTime >= duration - 2) forget(durable);
      else {
        played = pendingPlay = false;
        unavailable();
      }
    });
    card.addEventListener('click', event => {
      if (event.target.closest('a[href]')) remember();
    });
    window.addEventListener('pagehide', () => {
      remember();
      if (attempt) { finishAttempt(true); render(); }
    });
    window.addEventListener('pageshow', event => {
      if (eligible && !syncDevice()) return;
      // A frozen page may return after Clear library deleted a tab-only place.
      if (!durable && !attempt && !storageFailed) {
        const before = saved;
        restore();
        if (event.persisted && before !== saved) played = pendingPlay = false;
      }
    });
    document.addEventListener('visibilitychange', () => { if (document.hidden) remember(); });
    restore();
  }
})();
