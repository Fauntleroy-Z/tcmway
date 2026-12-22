// Optional, public topics only. This module has no access path from a query
// to a URL. It accepts only keys in the precompiled editorial list.
(() => {
  'use strict';
  const panel = document.getElementById('guide-vote');
  if (!panel) return;
  const question = panel.querySelector('.vote-question');
  const actions = panel.querySelector('.vote-choices');
  const result = panel.querySelector('[role="status"]');
  const topics = JSON.parse(panel.dataset.topics);
  const directory = new Map(topics.map(t => [t.key,t]));
  const pending = new Set();
  const sent = new Set();

  function allowed() {
    try {
      if (window.origin !== 'https://tcmway.net' || navigator.globalPrivacyControl ||
          navigator.doNotTrack === '1' || window.doNotTrack === '1') return false;
      if (window !== top && (parent !== top || !window.frameElement?.matches('iframe[data-entry]'))) return false;
      for (const page of new Set([window,top])) {
        const url = new URL(page.location.href);
        if (page.__TCMWAY_QA__ || url.hash === '#tcm-qa' || url.searchParams.has('ga4_live_test') ||
            url.searchParams.has('tcm_internal') ||
            page.sessionStorage.getItem('tcmway.analytics.qa.v1') === '1' ||
            page.localStorage.getItem('tcmway.analytics.off.v1') === '1') return false;
      }
      return true;
    } catch (_) { return false; }
  }

  function showState(button) {
    const code = button.dataset.code;
    button.disabled = pending.has(code) || sent.has(code);
    if (sent.has(code)) button.textContent = 'Feedback sent · ' + directory.get(button.dataset.topic).name;
  }

  async function vote(event, topic) {
    const button = event.currentTarget;
    const {code} = topic;
    if (!event.isTrusted || !button.isConnected || panel.hidden || !allowed() ||
        !/^v(?:0[1-9]|[1-4][0-9]|5[0-5])$/.test(code) || sent.has(code) || pending.has(code)) return;
    pending.add(code);
    showState(button);
    result.textContent = '';
    try {
      const response = await fetch('/terms/tally/' + code + '.txt', {
        method:'HEAD', mode:'same-origin', credentials:'omit', referrerPolicy:'no-referrer',
        cache:'no-store', redirect:'error', keepalive:true
      });
      if (response.status === 200) sent.add(code);
    } catch (_) { /* Leave a manual retry available. */ }
    pending.delete(code);
    for (const current of actions.children) {
      if (current.dataset.code !== code) continue;
      showState(current);
      result.textContent = sent.has(code) ? 'Feedback sent' : 'We couldn’t send your feedback. Please try again.';
    }
  }

  window.renderGuideVote = keys => {
    panel.hidden = true;
    actions.replaceChildren();
    result.textContent = '';
    if (!keys.length || !allowed()) return;
    const choices = keys.map(key => directory.get(key));
    if (choices.some(t => !t || t.kind !== choices[0].kind)) return;
    question.textContent = {
      hit: 'Vote for the entry you looked up to help us decide what to expand.',
      gap: 'Which entry should we add?',
      other: 'Missing a term? Report the gap without sharing the word.'
    }[choices[0].kind];
    for (const topic of choices) {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.code = topic.code;
      button.dataset.topic = topic.key;
      button.setAttribute('aria-describedby','vote-privacy');
      button.textContent = topic.kind === 'other' ? 'Report a missing term' :
        (topic.kind === 'hit' ? 'Vote for ' : 'Vote to add ') + topic.name;
      button.addEventListener('click',event => vote(event,topic));
      showState(button);
      actions.append(button);
    }
    panel.hidden = false;
  };
  for (const event of ['storage','pageshow','hashchange']) {
    window.addEventListener(event, () => { if (!allowed()) panel.hidden = true; });
  }
})();
