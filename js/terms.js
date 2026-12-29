// The HTML is the index. No network, analytics or stored search history.
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const frame = window.frameElement?.matches('iframe[data-entry]') ? window.frameElement : null;
  const input = byId('lookup');
  const entries = Array.from(document.querySelectorAll('.entry'));
  const groups = ['All', ...new Set(entries.map(node => node.dataset.group))];
  const rail = document.querySelector('.filters');
  const directory = byId('directory');
  const status = byId('status');
  const forms = new Map();
  const proposed = JSON.parse(byId('guide-vote')?.dataset.topics || '[]').filter(t=>t.kind==='gap');
  let group = 'All';
  const tidy = value => value.toLowerCase().normalize('NFC').replace(/['’]/g,'')
    .replace(/[-–—,，/]+/g,' ').trim().replace(/[?？!.。]+$/,'').trim().replace(/\s+/g,' ');
  const fold = value => tidy(value).normalize('NFD').replace(/[\u0300-\u036f]/g,'');
  const compact = s => s.replaceAll(' ','');

  function match(query, node) {
    if (!query) return true;
    const words = forms.get(node);
    // Tone marks remain meaningful when supplied. Unmarked "qi" is ambiguous.
    if (query === 'qi') return node.id === 'qi' || node.id === 'extraordinary';
    if (query === 'qí') return node.id === 'extraordinary';
    const term = compact(query);
    if (fold(query)!==query) return words.some(w=>compact(w)===term);
    return words.some(w=>compact(fold(w))===term);
  }
  function queryFor(value) {
    const raw = tidy(value.replace(/^[“‘(\s]+|[)”’;,\s]+$/g,''));
    return raw.replace(/^what (?:is|are) (?:the )?/,'').replace(/^what does (.+) mean$/,'$1');
  }

  // The archive has a compact list of public forms, not the definitions.
  // Use the same tone and ambiguity rules as the guide. Only label exact hits.
  const archive = document.querySelector('.archive-library a[data-term-lookup]');
  const termData = byId('archive-results')?.dataset.termIndex;
  if (archive && termData) {
    archive.id = 'archive-term';
    byId('archive-search').setAttribute('aria-controls', 'archive-results archive-questions archive-term');
    const index = JSON.parse(termData).map(([id, name, han, reading, aliases, article]) => {
      const row = {id, name, article};
      forms.set(row, [name, han, reading, ...aliases.split('|')].map(tidy));
      return row;
    });
    const original = archive.textContent;
    archive.showTerms = (value, showLabel) => {
      const query = value.length <= 96 && queryFor(value);
      const hits = query ? index.filter(entry => match(query, entry)) : [];
      const names = showLabel ? hits : [];
      const label = names.map(entry => entry.name).join(' · ');
      const caption = names.length === 1 ? 'Look up ' + label + ' →' :
        names.length ? 'Compare ' + label + ' →' : original;
      if (archive.textContent !== caption) archive.textContent = caption;
      archive.classList.toggle('term-hit', names.length > 0);
      // A separate tab receives at most one fixed, public entry ID.
      const href = names.length === 1 ? '/terms/#' + names[0].id : '/terms/';
      if (archive.getAttribute('href') !== href) archive.setAttribute('href', href);
      return hits.map(entry => entry.article);
    };
    return;
  }
  if (!input) return;

  if (frame) {
    document.body.classList.add('embedded');
    for (const a of document.querySelectorAll('a[href^="/"]')) {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
    }
  }
  for (const node of entries) {
    const formsForNode = [node.querySelector('.entry-name').textContent, node.querySelector('[lang]').textContent,
      node.querySelector('.reading').textContent.split('·')[1], ...node.dataset.aliases.split('|')];
    forms.set(node,formsForNode.map(tidy));
  }
  // Free text stays here. Only editorial keys cross the feedback boundary.
  function voteChoices(query, matches, exact) {
    if (!query || group !== 'All') return [];
    if (exact) return matches.map(node=>node.id);
    const normalize = value=>compact(fold(value).replace(/[()]/g,''));
    const term = normalize(query);
    const candidates = proposed.filter(t=>[t.name,...t.forms].some(w=>normalize(w)===term));
    if (candidates.length) return candidates.map(t=>t.key);
    // A complete proposal (e.g. Jing) may coexist with a prefix suggestion (jingluo).
    return matches.length ? [] : ['unlisted'];
  }
  function filter(auto = false) {
    const query = queryFor(input.value);
    const eligible = entries.filter(node=>group==='All'||group===node.dataset.group);
    let matches = eligible.filter(node=>match(query,node));
    const exact = matches.length>0;
    if (!exact && query.length>=2 && fold(query)===query && !query.includes(' ')) {
      matches = eligible.filter(node=>forms.get(node).some(w=>fold(w).startsWith(query)));
    }
    for (const node of entries) {
      node.hidden = !matches.includes(node);
      node.open = !node.hidden && auto && exact && !!query && matches.length===1;
    }
    for (const button of rail.children) button.setAttribute('aria-pressed',String(button.textContent===group));
    directory.open = !matches.length;
    window.renderGuideVote?.(voteChoices(query,matches,exact));
    status.textContent = !matches.length ? 'No match here. Try another spelling or check a source below.' :
      query==='qi' && matches.length===2 ? 'Two readings. Choose qì or qí.' :
      matches.length + (matches.length===1 ? ' entry' : ' entries') + (exact ? '' : ' starting with your search');
  }
  function showEntry(id,focus) {
    const node = entries.find(n=>n.id===id);
    if (!node) return;
    input.value = '';
    group = 'All';
    filter();
    node.open = true;
    byId('entries').prepend(node);
    status.textContent = 'Selected reading · '+node.querySelector('.entry-name').textContent;
    if (focus) {
      node.querySelector('summary').focus({preventScroll:true});
      node.scrollIntoView({block:'start'});
    }
  }
  rail.replaceChildren();
  for (const name of groups) {
    const button = document.createElement('button');
    button.type='button';
    button.textContent=name;
    button.onclick=()=>{group=name; input.value=''; filter()};
    rail.append(button);
  }
  input.addEventListener('compositionstart',()=>window.renderGuideVote?.([]));
  input.oninput=event=>{ if(!event.isComposing) filter(true) };
  input.addEventListener('compositionend',()=>filter(true));
  input.onkeydown=event=>{
    if(event.key!=='Enter'||event.isComposing||event.keyCode===229) return;
    event.preventDefault();
    const first = document.querySelector('.entry:not([hidden])');
    // For ambiguous readings, let the reader choose rather than picking by DOM order.
    if(first && document.querySelectorAll('.entry:not([hidden])').length===1) first.open=true;
    (first||directory).querySelector('summary').focus();
  };
  byId('clear').onclick=()=>{group='All'; input.value=''; filter(); input.focus()};
  for (const link of document.querySelectorAll('.related a')) {
    link.onclick=event=>{
      if (event.metaKey||event.ctrlKey||event.altKey||event.shiftKey) return;
      event.preventDefault();
      if (frame) showEntry(link.hash.slice(1),true);
      else if (location.hash===link.hash) showEntry(link.hash.slice(1),true);
      else location.hash=link.hash;
    };
  }
  for (const box of document.querySelectorAll('fieldset.try')) {
    const buttons=Array.from(box.querySelectorAll('button'));
    const feedback=box.querySelector('[role="status"]');
    buttons.forEach((button,i)=>{
      button.onclick=()=>{
        for(const b of buttons)b.setAttribute('aria-pressed',String(button===b));
        const correct=i===Number(box.dataset.answer);
        feedback.textContent=(correct?'Exactly. ':'Take another look. ')+feedback.dataset.feedback;
      };
    });
    box.hidden=false;
  }
  document.querySelector('.tools').hidden=false;
  const fromArchive = frame && window.parent.document.getElementById('archive-search');
  if (frame?.termSelection) {
    input.value = frame.termSelection;
    delete frame.termSelection;
  } else if (fromArchive?.value && fromArchive.value.length <= input.maxLength) input.value=fromArchive.value;
  filter(true);
  if (frame && !input.value) showEntry(frame.dataset.entry,false);
  else if (!frame) {
    const followHash=()=>showEntry(location.hash.slice(1),true);
    window.addEventListener('hashchange',followHash);
    followHash();
  }
})();
