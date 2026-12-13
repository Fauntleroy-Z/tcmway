(() => {
  const contents = document.querySelector('.article-toc');
  if (contents && window.matchMedia('(min-width: 761px)').matches) contents.open = true;

  const button = document.querySelector('.article-read-aloud');
  const body = document.querySelector('.story-body');
  if (!button || !body || !('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) return;

  const speech = window.speechSynthesis;
  const status = document.querySelector('.article-audio-status');
  let run = 0;
  let playing = false;
  let current = null;
  button.hidden = false;
  speech.getVoices();

  function reset() {
    ++run;
    playing = false;
    current = null;
    button.textContent = 'Read aloud';
    button.setAttribute('aria-pressed', 'false');
    speech.cancel();
  }

  function passages() {
    const story = body.cloneNode(true);
    story.querySelectorAll('aside, .related-posts, .medical-disclaimer').forEach(node => node.remove());
    const pieces = [];
    for (const element of story.querySelectorAll('h2, h3, p, li, figcaption')) {
      if (element.querySelector('p, li')) continue;
      const words = element.textContent.trim().split(/\s+/);
      let segment = '';
      for (const word of words) {
        if (segment.length + word.length > 175) {
          pieces.push(segment);
          segment = '';
        }
        segment += (segment ? ' ' : '') + word;
      }
      if (segment) pieces.push(segment);
    }
    return pieces;
  }

  function play(voice) {
    const pieces = passages();
    if (!pieces.length) return;
    const generation = ++run;
    let next = 0;
    playing = true;
    button.textContent = 'Stop reading';
    button.setAttribute('aria-pressed', 'true');
    function speakNext() {
      if (generation !== run) return;
      if (next >= pieces.length) {
        reset();
        return;
      }
      current = new SpeechSynthesisUtterance(pieces[next++]);
      current.voice = voice;
      current.lang = voice.lang;
      current.rate = .94;
      if (next === 1) current.onstart = () => {
        if (generation === run) document.dispatchEvent(new Event('tcm:read-aloud'));
      };
      current.onend = speakNext;
      current.onerror = () => {
        if (generation !== run) return;
        reset();
        status.textContent = 'Your device stopped reading. Press Read aloud to restart.';
      };
      speech.speak(current);
    }
    speakNext();
  }

  button.addEventListener('click', () => {
    status.textContent = '';
    if (playing) {
      reset();
      return;
    }
    const voice = speech.getVoices().find(v => v.localService && /^en(?:[-_]|$)/i.test(v.lang));
    if (!voice) {
      status.textContent = 'Read aloud needs an English voice installed on this device.';
      return;
    }
    play(voice);
  });
  window.addEventListener('pagehide', reset);
})();
