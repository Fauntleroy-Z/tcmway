// Dates are for the Hong Kong Observatory's December 2026 instant only.
(() => {
  const menu = document.getElementById('compare-city');
  if (menu && window.Intl) {
    const instant = new Date(document.querySelector('#clocks time').dateTime);
    const fallback = document.getElementById('clock-fallback');
    function show() {
      try {
        const fmt = opts => new Intl.DateTimeFormat('en-US', {...opts, timeZone:menu.value}).format(instant);
        const date = fmt({month:'short',day:'numeric',year:'numeric'});
        const time = fmt({hour:'numeric',minute:'2-digit'});
        document.getElementById('time-there').textContent = date+' · '+time;
        menu.hidden = false;
        fallback.hidden = true;
      } catch {
        menu.hidden = true;
        fallback.hidden = false;
        document.getElementById('time-there').textContent = 'Dec 6, 2026 · 6:53 PM';
      }
    }
    menu.addEventListener('change', show);
    show();
  }
  // A spoken article and its recorded excerpt should never play over each other.
  const clip = document.querySelector('#listen audio');
  if (clip) {
    clip.addEventListener('play', () => {
      document.querySelector('.listen-tts-btn.playing')?.click();
    });
    document.addEventListener('click', e => {
      // The clip's play handler also clicks Stop. Only starting speech should pause audio.
      if (e.target.closest('.listen-tts-btn:not(.playing)')) clip.pause();
    }, true);
  }
})();
