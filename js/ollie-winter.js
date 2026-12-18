(() => {
  'use strict';
  const key = 'tcmway.ollie.dongzhi.2026.v1';
  const petals = [...document.querySelectorAll('.petal')];
  const action = document.getElementById('color');
  const status = document.getElementById('saved');
  const count = document.getElementById('count');
  const chart = document.querySelector('.picture');
  const mark = document.querySelector('.mark');
  const next = document.querySelector('.next');
  let progress = { dates: [], petals: [] };
  let volatile = false;
  let invalid = false;
  let timer;

  function today() {
    const now = new Date();
    return [now.getFullYear(), String(now.getMonth()+1).padStart(2,'0'),
      String(now.getDate()).padStart(2,'0')].join('-');
  }

  function load() {
    if (volatile) return;
    let raw;
    try { raw = localStorage.getItem(key); }
    catch { volatile = true; return; }
    invalid = false;
    if (!raw) { progress = {dates: [], petals: []}; return; }
    try {
      const { dates, petals: ids } = JSON.parse(raw);
      if (!Array.isArray(dates) || !Array.isArray(ids) || dates.length !== ids.length ||
          ids.length > petals.length || new Set(ids).size !== ids.length ||
          ids.some(id => !Number.isInteger(id) || !petals[id]) ||
          dates.some((date,i) => typeof date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(date)
            || (i && date <= dates[i-1]))) throw new Error();
      progress = { dates, petals: ids };
    } catch { invalid = true; }
  }

  function render() {
    load();
    const n = progress.petals.length;
    const finished = n === petals.length;
    const last = progress.dates[n-1];
    const locked = last >= today();
    action.disabled = invalid || locked || finished;
    action.textContent = invalid ? 'Progress unavailable' : finished ? 'All 81 colored' :
      locked ? 'Done for today' : 'Color a petal';
    chart.classList.toggle('ready', !action.disabled);
    petals.forEach((p,i) => p.classList.toggle('red',progress.petals.includes(i)));
    count.textContent = n + ' / ' + petals.length;
    mark.setAttribute('aria-label',n+' of '+petals.length+' petals colored');
    next.textContent = finished ? 'All nine nines in bloom!' : locked ? 'See you tomorrow.' : 'One petal a day.';
    status.textContent = invalid ? 'Your saved chart could not be read. It has been left untouched.' :
      volatile ? 'Storage is unavailable. Changes last only while this page is open.' :
      finished ? 'Your winter is in full bloom. Saved in this browser.' :
      last > today() ? 'Your last entry is dated '+last+'. Check your device date.' :
      locked ? 'Saved in this browser. Your next petal opens at local midnight.' :
      'Choose a petal or use the button. Progress saves in this browser.';
    clearTimeout(timer);
    const midnight = new Date();
    midnight.setHours(24,0,0,0);
    timer = setTimeout(render, Math.max(100,midnight.getTime()-Date.now()+100));
  }

  function color(i) {
    render();
    if (action.disabled) return;
    if (i === undefined) i = petals.findIndex(p => !p.classList.contains('red'));
    if (i < 0 || progress.petals.includes(i)) return;
    progress.petals.push(i);
    progress.dates.push(today());
    if (!volatile) {
      try { localStorage.setItem(key, JSON.stringify(progress)); }
      catch { volatile = true; }
    }
    render();
  }

  action.addEventListener('click', () => color());
  chart.addEventListener('click', e => {
    const i = petals.indexOf(e.target);
    if (i >= 0) color(i);
  });
  window.addEventListener('storage', e => { if (!e.key || e.key === key) render(); });
  for (const event of ['pageshow','focus']) window.addEventListener(event,render);
  document.addEventListener('visibilitychange',render);
  render();
})();
