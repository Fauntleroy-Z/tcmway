// Search the rendered index only. Never put a reader's query in URLs or analytics.
(() => {
  const panel = document.getElementById('archive-filters');
  const results = document.getElementById('archive-results');
  if (!panel || !results) return;

  const input = document.getElementById('archive-search');
  const topic = document.getElementById('archive-topic');
  const status = document.getElementById('archive-count');
  const termLink = document.getElementById('archive-term');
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
    return query.replace(/^(?:what is|what are|why|how do i|how can i) (?:(?:a|an|the) )?/, '');
  }

  // Alternative question forms resolve to an existing editorial phrase.
  // All words must be accounted for, including the calendar or craft context.
  const alternatives = [
    [/^why (?:are (?:the )?lunar dates (?:printed|shown|listed)|do (?:the )?lunar dates appear) (?:alongside|next to|with) (?:the )?solar terms$/, 'lunisolar'],
    [/^why (?:is (?:dongzhi|the winter solstice)|does (?:dongzhi|the winter solstice) fall) (?:a day (?:earlier|later)|on different (?:calendar )?dates)(?: here)?$/, 'dongzhi date'],
    [/^is (?:the )?(?:lunar date of dongzhi|dongzhis lunar date) (?:always )?(?:fixed|the same)$/, 'dongzhi lunar date'],
    [/^冬至的?农历日期(?:是固定的|固定|每年一样)吗$/, '冬至农历日期'],
    [/^消寒图为什么(?:有|是)(?:八十一|81)(?:个花|花)?瓣$/, '81 petals'],
    [/^why (?:does (?:a|the) winter chart have 81 petals|are there 81 petals (?:on|in) (?:a|the) winter chart)$/, '81 petals'],
    [/^(?:i forgot to|what if i forget to|i didnt) (?:colou?r|fill in|paint) (?:a|one|my) petal(?: yesterday| today)?$/, 'missed a petal'],
    [/^(?:what if i|i) missed (?:a|one) day on (?:my|the) winter chart$/, 'missed a day'],
    [/^(?:when|how) (?:do|should|can) i (?:start|begin) (?:a|my|the) winter chart (?:in (?:the southern hemisphere|australia|new zealand)|outside china)$/, 'southern hemisphere']
  ];

  function filterQuestions(raw) {
    if (!guide) return [];
    const query = phrase(raw);
    const subject = questionSubject(query);
    const related = query.length <= 128 && alternatives.find(([pattern]) => pattern.test(query))?.[1];
    const matched = [];
    for (const {link, group, phrases} of questions) {
      const eligible = group && (!topic.value || topic.value === group.section.dataset.topic);
      const matches = phrases.has(query) || phrases.has(subject) || phrases.has(related);
      link.hidden = !eligible || !matches || matched.length >= 2;
      if (!link.hidden) matched.push(link.dataset.story);
    }
    guide.hidden = matched.length === 0;
    return matched;
  }

  const total = groups.reduce((n, group) => n + group.entries.length, 0);
  function filter() {
    const raw = input.value.trim();
    const lookup = /^#?\s*(fn)?\s*0*(\d+)$/i.exec(raw);
    const id = lookup && (lookup[1] ? 'fn' + lookup[2].padStart(2, '0') : lookup[2]);
    const words = normalize(raw);
    const terms = words.split(' ');
    // Also show the reviewed source when its article title uses different words.
    // The topic filter still applies, and each article keeps one original row.
    const sources = filterQuestions(raw);
    const related = termLink?.showTerms?.(raw, !topic.value) || [];
    const termsFound = topic.value ? 0 : related.length;
    const matched = sources.length;
    let found = 0;
    for (const {section, entries} of groups) {
      const inTopic = !topic.value || topic.value === section.dataset.topic;
      let visible = 0;
      for (const entry of entries) {
        const matches = !raw || sources.includes(entry.path) || related.includes(entry.id) || (lookup ? entry.id === id : words.length > 0 &&
          (terms.every(term => entry.text.includes(term)) ||
           (words.length > 2 && entry.compact.includes(terms.join('')))));
        entry.row.hidden = !inTopic || !matches;
        if (!entry.row.hidden) ++visible;
      }
      section.hidden = visible === 0;
      found += visible;
    }
    empty.hidden = found !== 0 || matched !== 0 || termsFound !== 0;
    status.textContent = raw || topic.value ? `Showing ${found} of ${total} articles` : `${total} articles`;
    if (termsFound) status.textContent += termsFound === 1 ? ' · 1 term' : ' · ' + termsFound + ' terms';
    if (matched) status.textContent += matched === 1 ? ' · 1 question' : ' · 2 questions';
  }

  input.addEventListener('input', filter);
  input.addEventListener('keydown', event => {
    if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229) return;
    const first = guide?.querySelector('a:not([hidden])') || (termLink?.classList.contains('term-hit') && termLink);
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
  // Unlock only after filtering and all handlers are ready. A failed script
  // leaves the static archive and guide usable, with no moving controls.
  if (input.dataset.hint) input.placeholder = input.dataset.hint;
  input.disabled = topic.disabled = false;
  panel.removeAttribute('inert');
  panel.hidden = false;
})();
