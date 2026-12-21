// Search the rendered index only. Never put a reader's query in URLs or analytics.
(() => {
  const panel = document.getElementById('archive-filters');
  const results = document.getElementById('archive-results');
  if (!panel || !results) return;

  const input = document.getElementById('archive-search');
  const topic = document.getElementById('archive-topic');
  const status = document.getElementById('archive-count');
  const empty = document.getElementById('archive-empty');

  function normalize(text) {
    return text.normalize('NFKD').toLowerCase()
      .replace(/[\u0300-\u036f’']/g, '')
      .replace(/[^a-z0-9\u3400-\u9fff]+/g, ' ').trim();
  }

  const groups = Array.from(results.querySelectorAll('[data-topic]'), section => {
    const entries = Array.from(section.querySelectorAll('li'), row => {
      const link = row.querySelector('a');
      const id = row.dataset.number.toLowerCase();
      const text = normalize([link.textContent, row.dataset.keywords,
        link.pathname.split('/').pop().replace(/^(fn)?\d+-|\.html$/gi, ''), section.dataset.topic,
        section.querySelector('h2').textContent, id.startsWith('fn') ? 'field note' : ''].join(' '));
      return {row, id, path: link.pathname, text, compact: text.replaceAll(' ', '')};
    });
    return {section, entries};
  });

  // Question lookup accepts whole, reviewed phrases. Never drop unfamiliar words.
  function phrase(value) {
    return value.normalize('NFKD').toLowerCase()
      .replace(/[\u0300-\u036f]/g, '').replace(/[’']/g, '')
      .replace(/[-–—,，\s]+/g, ' ').trim().replace(/[?？.!。]+$/, '').trim();
  }

  const guide = document.getElementById('archive-questions');
  const questions = Array.from(guide?.querySelectorAll('a[data-aliases]') || [], link => {
    const terms = [link.textContent, ...link.dataset.aliases.split('|')];
    const group = groups.find(group => group.entries.some(entry => entry.path === link.dataset.story));
    return {link, group, phrases: new Set(terms.map(phrase))};
  });

  // Allow a short question around a phrase, but never match part of a longer request.
  function questionSubject(query) {
    const meaning = /^what does (.+) mean$/.exec(query);
    if (meaning) return meaning[1];
    return query.replace(/^(?:what is|why|how do i|how can i) (?:the )?/, '');
  }

  function filterQuestions(raw) {
    if (!guide) return 0;
    const query = phrase(raw);
    const subject = questionSubject(query);
    let matched = 0;
    for (const {link, group, phrases} of questions) {
      const eligible = group && (!topic.value || topic.value === group.section.dataset.topic);
      const matches = phrases.has(query) || phrases.has(subject);
      link.hidden = !eligible || !matches || matched >= 2;
      if (!link.hidden) matched++;
    }
    guide.hidden = matched === 0;
    return matched;
  }

  const total = groups.reduce((n, group) => n + group.entries.length, 0);
  function filter() {
    const raw = input.value.trim();
    const lookup = /^#?\s*(fn)?\s*0*(\d+)$/i.exec(raw);
    const id = lookup && (lookup[1] ? 'fn' + lookup[2].padStart(2, '0') : lookup[2]);
    const words = normalize(raw);
    const terms = words.split(' ');
    let found = 0;
    for (const {section, entries} of groups) {
      const inTopic = !topic.value || topic.value === section.dataset.topic;
      let visible = 0;
      for (const entry of entries) {
        const matches = !raw || (lookup ? entry.id === id : words.length > 0 &&
          (terms.every(term => entry.text.includes(term)) ||
           (words.length > 2 && entry.compact.includes(terms.join('')))));
        entry.row.hidden = !inTopic || !matches;
        if (!entry.row.hidden) ++visible;
      }
      section.hidden = visible === 0;
      found += visible;
    }
    const matched = filterQuestions(raw);
    empty.hidden = found !== 0 || matched !== 0;
    status.textContent = raw || topic.value ? `Showing ${found} of ${total} articles` : `${total} articles`;
    if (matched) status.textContent += matched === 1 ? ' · 1 question' : ' · 2 questions';
  }

  input.addEventListener('input', filter);
  input.addEventListener('keydown', event => {
    if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229) return;
    const first = guide?.querySelector('a:not([hidden])');
    if (first) {
      event.preventDefault();
      first.focus();
      first.scrollIntoView({block: 'center'});
    }
  });
  topic.addEventListener('change', filter);
  panel.querySelector('button').addEventListener('click', () => {
    input.value = topic.value = '';
    filter();
    input.focus();
  });
  window.addEventListener('pageshow', filter);
  filter();
  panel.hidden = false;
})();
