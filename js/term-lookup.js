// Enhance normal links only on request. No term or archive query in the frame URL.
(() => {
  'use strict';
  if (!window.HTMLDialogElement || !HTMLDialogElement.prototype.showModal) return;

  function openGuide(trigger, selected = "", returnTo = trigger) {
    const dialog = document.createElement('dialog');
    dialog.className = 'term-dialog';
    dialog.setAttribute('aria-label', 'Words in context');
    const bar = document.createElement('div');
    const page = document.createElement('a');
    page.href = selected ? '/terms/' : trigger.getAttribute('href');
    page.target = '_blank';
    page.rel = 'noopener noreferrer';
    page.textContent = 'Full guide ↗';
    const close = document.createElement('button');
    close.type = 'button';
    close.textContent = document.querySelector('.episode') ? 'Back to episodes ×' :
      document.querySelector('#archive-search') ? 'Back to archive ×' : 'Back to reading ×';
    close.autofocus = true;
    bar.append(page, close);
    const frame = document.createElement('iframe');
    frame.title = 'Look up a term';
    frame.referrerPolicy = 'no-referrer';
    frame.dataset.entry = selected ? '' : trigger.hash.slice(1);
    frame.termSelection = selected;
    frame.src = '/terms/';
    const warning = document.createElement('p');
    warning.hidden = true;
    warning.setAttribute('role', 'status');
    warning.textContent = 'The guide could not load here. Open the full guide in a new tab.';
    dialog.append(bar, warning, frame);
    // Keep a working direct link even when a frame is blocked or slow.
    const slow = setTimeout(() => { warning.hidden = false; }, 10000);
    document.body.append(dialog);
    let destination;
    function dismiss(target) {
      destination = target;
      dialog.close();
    }
    close.onclick = () => dismiss();
    dialog.onclick = event => { if (event.target === dialog) dismiss(); };
    dialog.onclose = () => {
      document.documentElement.classList.remove('term-modal-open');
      clearTimeout(slow);
      dialog.remove();
      if (!destination) {
        // The floating selection button disappears. Restore the reading position,
        // including the point from which the next Tab should continue.
        let target = returnTo;
        if (!target?.isConnected || !target.getClientRects().length) target = lookup;
        if (target?.isConnected) {
          if (target.tabIndex < 0 && !target.hasAttribute('tabindex')) {
            target.tabIndex = -1;
            target.addEventListener('blur', () => {
              if (target.getAttribute('tabindex') === '-1') target.removeAttribute('tabindex');
            }, {once: true});
          }
          target.focus({preventScroll: true});
        }
        return;
      }
      if (!destination.hasAttribute('tabindex')) destination.tabIndex = -1;
      destination.focus({preventScroll: true});
      destination.scrollIntoView({block:'start'});
    };
    frame.addEventListener('load', () => {
      const doc = frame.contentDocument;
      clearTimeout(slow);
      warning.hidden = Boolean(doc?.getElementById('entries'));
      if (!warning.hidden) {
        frame.hidden = true;
        return;
      }
      frame.hidden = false;
      // Only a published entry ID can become the full-guide destination.
      const current = () => {
        const open = doc.querySelectorAll('#entries .entry[open]');
        const id = open.length === 1 ? open[0].id : '';
        page.href = /^[a-z][a-z-]*$/.test(id) ? '/terms/#' + id : '/terms/';
      };
      current();
      doc.addEventListener('toggle', current, true);
      doc.addEventListener('keydown', event => {
        if (event.key === 'Escape' && !event.isComposing) {
          event.preventDefault();
          dismiss();
        }
      });
      doc.addEventListener('click', event => {
        const link = event.target.closest('a');
        if (link && event.isTrusted) {
          if (link.matches('.ref-link')) document.dispatchEvent(new Event('term_guide_source'));
          else if (link.matches('.go-read')) document.dispatchEvent(new Event('term_guide_passage'));
          else if (link.pathname === '/podcast/' && link.hash) document.dispatchEvent(new Event('term_guide_episode'));
        }
        if (!link || link.origin !== location.origin || link.pathname !== location.pathname.replace(/index\.html$/, '') ||
            !link.hash || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        const target = document.getElementById(link.hash.slice(1));
        if (target) {
          event.preventDefault();
          dismiss(target);
        }
      });
    });
    dialog.showModal();
    document.dispatchEvent(new Event('term_guide_open'));
    document.documentElement.classList.add('term-modal-open');
  }

  for (const trigger of document.querySelectorAll('a[data-term-lookup]')) {
    trigger.setAttribute('aria-haspopup','dialog');
    trigger.addEventListener('click', event => {
      if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey ||
          event.shiftKey || event.altKey) return;
      openGuide(trigger);
      event.preventDefault();
    });
  }
  // A text selection is transient, is limited to the article and is used only on demand.
  const article = document.querySelector('main article');
  const lookup = article?.querySelector('a[data-term-lookup]');
  if (!lookup) return;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'selected-term';
  button.hidden = true;
  button.setAttribute('aria-haspopup', 'dialog');
  button.textContent = 'Look up selection';
  document.body.append(button);
  let phrase = '';
  const update = () => {
    const selection = window.getSelection();
    const inside = selection && !selection.isCollapsed &&
      article.contains(selection.anchorNode) && article.contains(selection.focusNode);
    const text = inside ? selection.toString().trim() : '';
    phrase = text.length <= 64 && !document.querySelector('.term-dialog') ? text : '';
    button.hidden = !phrase;
  };
  document.addEventListener('selectionchange', update);
  button.addEventListener('mousedown', event => event.preventDefault());
  button.onclick = () => {
    if (!phrase) return;
    const selection = window.getSelection();
    const start = selection?.rangeCount ? selection.getRangeAt(0).startContainer : null;
    const anchor = start?.nodeType === Node.ELEMENT_NODE ? start : start?.parentElement;
    const block = anchor?.closest('a[href],button,summary,p,li,dt,dd,h1,h2,h3,h4,figcaption,blockquote,td,th');
    openGuide(button, phrase, block && article.contains(block) ? block : lookup);
    phrase = '';
    button.hidden = true;
  };
})();
