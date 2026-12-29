// The plain link works without JS. A deliberate expansion fetches just one
// same-origin reading page. Only a playback button may start the native player.
(() => {
  'use strict';
  const node = (tag, text, name) => {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (name) el.className = name;
    if (tag === 'button') el.type = 'button';
    return el;
  };

  for (const link of document.querySelectorAll('.episode a.ei-read')) {
    const card = link.closest('.episode');
    const audio = card.querySelector('audio');
    const id = card.id;
    if (!audio || !/^ep(29|30)$/.test(id) || !window.fetch ||
        link.getAttribute('href') !== '/podcast/' + id + '-transcript.html') continue;

    const details = node('details', '', 'ei-reader');
    const summary = node('summary', 'Read transcript');
    const status = node('span');
    status.setAttribute('role', 'status');
    summary.setAttribute('aria-label', 'Read transcript, episode ' + id.slice(2));
    link.replaceWith(details);
    link.textContent = 'Text-only page →';
    details.append(summary, link, status);
    let phase = 'idle';

    details.addEventListener('toggle', async () => {
      if (!details.open || phase !== 'idle') return;
      phase = 'pending';
      status.textContent = 'Loading text…';
      const abort = new AbortController();
      const timeout = setTimeout(() => abort.abort(), 9000);
      try {
        const response = await fetch(link.getAttribute('href'), {
          mode: 'same-origin', credentials: 'omit', referrerPolicy: 'no-referrer',
          signal: abort.signal, redirect: 'error'
        });
        if (!response.ok) throw Error();
        const doc = new DOMParser().parseFromString(await response.text(), 'text/html');
        const rows = doc.querySelectorAll('#text-' + id + ' > p');
        if (rows.length !== Number(link.dataset.rows)) throw Error();
        const body = node('div', '', 'ei-lines');
        let last = -1;
        for (const row of rows) {
          const time = row.querySelector('time');
          const line = row.querySelector('span');
          const ms = Number(time.dataset.ms);
          if (!Number.isSafeInteger(ms) || ms <= last || ms >= 1230000 ||
              !/^\d\d:\d\d$/.test(time.textContent) || !line?.textContent) throw Error();
          last = ms;
          // Only copy checked text and time values, never remote DOM or event handlers.
          const play = node('button', time.textContent);
          play.dataset.ms = ms;
          play.setAttribute('aria-label', 'Play from ' + time.textContent);
          const p = node('p');
          p.append(play, ' ', node('span', line.textContent));
          body.append(p);
        }

        const bar = node('div', '', 'ei-bar');
        const toggle = node('button');
        const player = node('a', 'Player ↑');
        player.href = '#' + id;
        const close = node('button','Close');
        close.setAttribute('aria-label','Close transcript');
        close.onclick = () => {
          details.open = false;
          summary.focus();
          summary.scrollIntoView({block: 'center'});
        };
        const note = node('span');
        note.setAttribute('role','status');
        const sync = () => {toggle.textContent = audio.paused ? 'Play' : 'Pause';};
        for (const event of ['play', 'pause', 'ended']) audio.addEventListener(event, sync);
        sync();
        let ticket = 0;
        function listen(ms) {
          const resume = card.querySelector('.catalog-resume');
          if (resume && !resume.hidden && resume.textContent === 'Cancel') {
            note.textContent = 'The player is resuming. Wait or cancel there first.';
            return;
          }
          const request = ++ticket;
          note.textContent = '';
          const failed = () => {
            if (ticket !== request) return;
            sync();
            note.textContent = 'Couldn’t play. Try the player above.';
          };
          try {
            if (audio.error || audio.networkState === audio.NETWORK_NO_SOURCE) audio.load();
            if (ms !== undefined) audio.currentTime = ms / 1000;
            audio.play().catch(failed);
          } catch { failed(); }
        }
        toggle.onclick = () => {
          if (audio.paused) listen();
          else { ++ticket; audio.pause(); }
        };
        body.onclick = event => {
          const button = event.target.closest('button[data-ms]');
          if (button) listen(Number(button.dataset.ms));
        };
        bar.append(toggle, player, close, note);
        status.textContent = 'Select a time to listen from there.';
        details.append(bar, body);
        phase = 'ready';
      } catch {
        phase = 'idle';
        status.textContent = 'Open the text-only page, or close and try again.';
      } finally { clearTimeout(timeout); }
    });
  }
})();
