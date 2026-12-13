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
      return {row, id, text, compact: text.replaceAll(' ', '')};
    });
    return {section, entries};
  });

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
    empty.hidden = found !== 0;
    status.textContent = raw || topic.value ? `Showing ${found} of ${total} articles` : `${total} articles`;
  }

  input.addEventListener('input', filter);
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
