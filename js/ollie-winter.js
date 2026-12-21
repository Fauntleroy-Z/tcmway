(() => {
  'use strict';
  const firstYear = 2026;
  const total = 81;
  const prefix = 'tcmway.ollie.dongzhi.';
  const seasonKey = year => prefix + year + '.v1';
  const yearPattern = /^tcmway\.ollie\.dongzhi\.(\d{4})\.v1$/;
  const shelf = document.getElementById('winter-shelf');
  const action = document.getElementById('color');
  const chart = action && document.querySelector('.picture');
  if (!shelf && !chart) return;

  const petals = chart ? [...chart.querySelectorAll('.petal')] : [];
  const status = chart && document.getElementById('saved');
  const count = chart && document.getElementById('count');
  const mark = chart && chart.querySelector('.mark');
  const next = chart && chart.querySelector('.next');
  let timer, transient = null, lastSnapshot = null, wasProminent;

  const empty = () => ({dates: [], petals: []});
  const dateKey = now => [
    now.getFullYear(), String(now.getMonth()+1).padStart(2,'0'),
    String(now.getDate()).padStart(2,'0')
  ].join('-');
  // This is a personal chart's annual grouping, not the astronomical solstice.
  // December opens a new winter; January through November retain that winter.
  const winterYear = now => now.getFullYear() - (now.getMonth() < 11 ? 1 : 0);
  const label = year => year + '–' + String(year + 1).slice(-2);
  const prominent = now => now.getMonth() === 11 || now.getMonth() <= 2;

  function validDate(date) {
    if (typeof date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return false;
    const instant = new Date(date + 'T00:00:00Z');
    return Number.isFinite(instant.getTime()) && instant.toISOString().slice(0,10) === date;
  }

  function parse(raw) {
    if (raw === null) return empty();
    const {dates, petals: ids} = JSON.parse(raw);
    if (!Array.isArray(dates) || !Array.isArray(ids) || dates.length !== ids.length ||
        ids.length > total || new Set(ids).size !== ids.length ||
        ids.some(id => !Number.isInteger(id) || id < 0 || id >= total) ||
        dates.some((date,i) => !validDate(date) || (i && date <= dates[i-1]))) {
      throw new Error('Invalid winter chart');
    }
    return {dates, petals: ids};
  }

  function localSnapshot(now) {
    const requested = Math.max(firstYear,winterYear(now));
    const years = [];
    for (let i = 0; i < localStorage.length; i++) {
      const m = yearPattern.exec(localStorage.key(i) || '');
      const year = m && Number(m[1]);
      if (year >= firstYear && year < 9999) years.push(year);
    }
    // A clock rollback across December must not reopen an older chart.
    const year = Math.max(requested,...years);
    const raw = localStorage.getItem(seasonKey(year));
    let progress = empty(), invalid = false;
    try { progress = parse(raw); } catch { invalid = true; }
    let previous = null;
    const earlier = years.filter(y => y < year).sort((a,b) => b-a);
    for (const y of earlier) {
      const old = localStorage.getItem(seasonKey(y));
      try {
        const oldProgress = parse(old);
        if (oldProgress.petals.length) {
          previous = {year:y, count:oldProgress.petals.length};
          break;
        }
      } catch { /* Preserve malformed historical records without rewriting them. */ }
    }
    return {year, progress, invalid, available:true, previous};
  }

  function inMemory(now) {
    const year = Math.max(firstYear,winterYear(now),transient?.year || 0);
    if (!transient || transient.year !== year) {
      const known = lastSnapshot?.year === year ? lastSnapshot : null;
      transient = {year, progress:known?.progress || empty(), invalid:known?.invalid || false,
        available:false, previous:known?.previous || null};
    }
    return transient;
  }

  function snapshot(now) {
    if (chart && transient) return inMemory(now);
    try {
      lastSnapshot = localSnapshot(now);
      return lastSnapshot;
    } catch {
      return chart ? inMemory(now) :
        {year:Math.max(firstYear,winterYear(now)), progress:empty(), invalid:false, available:false, previous:null};
    }
  }

  function state(now) {
    const data = snapshot(now);
    const n = data.progress.petals.length;
    const last = data.progress.dates[n-1];
    const today = dateKey(now);
    return {...data, n, today, finished:n === total,
      clockBack:data.year > winterYear(now) || last > today,
      doneToday:last === today};
  }

  function description(s) {
    if (s.invalid) return 'Your saved chart could not be read. It has been left untouched.';
    if (s.clockBack) return 'Your saved chart is ahead of this device date. Check your date and time zone.';
    if (!s.available && shelf) return 'Progress is unavailable in this browser. You can still open the chart.';
    if (s.finished) return 'All 81 petals are colored. Your winter is in full bloom.';
    if (s.doneToday) return 'You have colored today’s petal. The next one opens at local midnight.';
    if (!s.n) return 'Choose a day to begin your personal winter count.';
    return 'One petal is available today.';
  }

  function renderShelf(s,now) {
    const known = s.available && !s.invalid;
    shelf.querySelector('#winter-year').textContent = label(s.year) + ' chart';
    shelf.querySelector('#winter-count').textContent = known ? s.n + ' / 81 petals' : 'Progress unavailable';
    const progress = shelf.querySelector('#winter-progress');
    progress.hidden = !known;
    progress.value = known ? s.n : 0;
    shelf.querySelector('#winter-status').textContent = description(s);
    const link = shelf.querySelector('#winter-open');
    link.textContent = !known || s.clockBack || s.doneToday || s.finished ? 'View winter chart' :
      s.n ? 'Color today’s petal' : 'Open winter chart';
    const archive = shelf.querySelector('#winter-archive');
    archive.hidden = !s.previous;
    archive.textContent = s.previous ? 'Previous ' + label(s.previous.year) + ' chart: ' +
      s.previous.count + ' / 81 petals saved.' : '';

    // Leave manual expand/collapse alone until the seasonal display changes.
    const active = prominent(now);
    if (wasProminent !== active) {
      shelf.open = active;
      wasProminent = active;
    }
  }

  function renderChart(s) {
    const disabled = s.invalid || s.clockBack || s.doneToday || s.finished;
    action.disabled = disabled;
    action.textContent = s.invalid ? 'Progress unavailable' : s.finished ? 'All 81 colored' :
      s.clockBack ? 'Check device date' : s.doneToday ? 'Done for today' : 'Color a petal';
    chart.classList.toggle('ready', !disabled);
    petals.forEach((p,i) => p.classList.toggle('red',s.progress.petals.includes(i)));
    count.textContent = s.n + ' / ' + total;
    mark.setAttribute('aria-label',s.n + ' of ' + total + ' petals colored');
    next.textContent = s.finished ? 'All nine nines in bloom!' : s.clockBack ? 'Check your device date.' :
      s.doneToday ? 'See you tomorrow.' : 'One petal a day.';
    const info = description(s);
    status.textContent = info + (s.invalid || s.clockBack ? '' :
      !s.available ? ' Changes last only while this page is open.' : s.n ? ' Saved in this browser.' : ' Progress saves here after the first petal.');
    const year = document.getElementById('winter-chart-year');
    if (year) year.textContent = label(s.year) + ' personal chart';
  }

  function render() {
    const now = new Date();
    const s = state(now);
    if (shelf) renderShelf(s,now);
    if (chart) renderChart(s);
    clearTimeout(timer);
    const midnight = new Date(now);
    midnight.setHours(24,0,0,0);
    // Refresh both at local midnight and after a clock/time-zone change while open.
    timer = setTimeout(render,Math.max(100,Math.min(60000,midnight.getTime()-now.getTime()+100)));
    return s;
  }

  function color(i) {
    const s = render(); // Re-read the current winter immediately before an explicit write.
    if (action.disabled) return;
    if (i === undefined) i = petals.findIndex((_,index) => !s.progress.petals.includes(index));
    if (!Number.isInteger(i) || i < 0 || i >= total || s.progress.petals.includes(i)) return;
    const progress = {dates:[...s.progress.dates,s.today],petals:[...s.progress.petals,i]};
    if (!s.available) transient = {...s,progress};
    else {
      try { localStorage.setItem(seasonKey(s.year),JSON.stringify(progress)); }
      catch { transient = {...s,progress,available:false}; }
    }
    render();
  }

  if (chart) {
    action.addEventListener('click', () => color());
    chart.addEventListener('click', e => {
      const i = petals.indexOf(e.target);
      if (i >= 0) color(i);
    });
  }
  window.addEventListener('storage', e => { if (!e.key || yearPattern.test(e.key)) render(); });
  for (const event of ['pageshow','focus']) window.addEventListener(event,render);
  document.addEventListener('visibilitychange',render);
  render();
})();
