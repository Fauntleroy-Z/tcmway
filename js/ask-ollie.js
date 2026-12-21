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

  for (const button of buttons) button.addEventListener('click', () => select(button));
  picker.hidden = false;
  select(buttons[0]);
})();
