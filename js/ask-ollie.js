// A fixed set of culture topics. The selection is only a view of the page.
(() => {
  'use strict';
  const picker = document.getElementById('ask-picker');
  const results = document.getElementById('ask-results');
  if (!picker || !results) return;
  const buttons = [...picker.querySelectorAll('button[data-topic]')];
  const cards = [...results.querySelectorAll('[data-topics]')];
  const count = picker.querySelector('#ask-count');

  function select(button) {
    const topic = button.dataset.topic;
    for (const choice of buttons) {
      choice.setAttribute('aria-pressed', String(choice === button));
    }
    let visible = 0;
    for (const card of cards) {
      card.hidden = topic !== 'all' && !card.dataset.topics.split(' ').includes(topic);
      if (!card.hidden) visible++;
    }
    count.textContent = visible + (visible === 1 ? ' question' : ' questions');
  }

  function showLinkedQuestion() {
    const card = cards.find(row => '#' + row.id === location.hash);
    if (!card) return;
    if (card.hidden) select(buttons[0]);
    card.focus({preventScroll: true});
    card.scrollIntoView({block: 'start'});
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      if (cards.some(row => '#' + row.id === location.hash)) {
        try {
          history.replaceState(history.state, '', location.pathname + location.search);
        } catch {
          // Filters still work if history updates are blocked.
        }
      }
      select(button);
    });
  }
  window.addEventListener('hashchange', showLinkedQuestion);

  // Keep the reading context on this history entry only. A fresh visit starts at All.
  results.addEventListener('click', event => {
    const link = event.target.closest('a');
    if (!link || link.target || event.defaultPrevented || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey || link.origin !== location.origin) return;
    const card = link.closest('[data-question]');
    const ask = {
      topic: picker.querySelector('[aria-pressed="true"]').dataset.topic,
      question: card.dataset.question,
      link: [...card.querySelectorAll('a')].indexOf(link),
      expanded: cards.filter(row => row.querySelector('details').open)
        .map(row => row.dataset.question)
    };
    try {
      history.replaceState({...history.state, ask}, '');
    } catch {
      // Navigation is still available when the browser disallows history updates.
    }
  });

  function restore(event) {
    const navigation = performance.getEntriesByType('navigation')[0];
    if (!event.persisted && navigation && navigation.type !== 'back_forward') return;
    const saved = history.state?.ask;
    const choice = buttons.find(button => button.dataset.topic === saved?.topic);
    const card = cards.find(row => row.dataset.question === saved?.question);
    if (!choice || !card || !Array.isArray(saved.expanded)) return;
    select(choice);
    if (card.hidden) {
      select(buttons[0]);
      return;
    }
    for (const row of cards) {
      row.querySelector('details').open = saved.expanded.includes(row.dataset.question);
    }
    if (!Number.isInteger(saved.link)) return;
    const link = card.querySelectorAll('a')[saved.link];
    if (!link || !link.getClientRects().length) return;
    // Let the browser restore its scroll position before checking the fixed bottom bar.
    requestAnimationFrame(() => {
      link.focus({preventScroll: true});
      const {top, bottom} = link.getBoundingClientRect();
      const tabs = document.getElementById('tcm-phone-tabs');
      const limit = tabs ? tabs.getBoundingClientRect().top : innerHeight;
      if (top < 0 || bottom > limit) link.scrollIntoView({block: 'center'});
    });
  }

  picker.hidden = false;
  select(buttons[0]);
  showLinkedQuestion();
  window.addEventListener('pageshow', restore);
})();
