(() => {
  if (!(navigator.standalone === true || window.matchMedia('(display-mode: standalone)').matches)) return;
  if (document.getElementById('tcm-phone-tabs')) return;
  // The native Safari controls are not present in a Home Screen window.
  const bar=document.createElement('nav');
  bar.id='tcm-phone-tabs';
  bar.setAttribute('aria-label','App navigation');
  bar.setAttribute('data-reader-extra','');
  const style=document.createElement('style');
  style.textContent=`
  html{scroll-padding-bottom:calc(72px + env(safe-area-inset-bottom))}
  body{padding-bottom:calc(72px + env(safe-area-inset-bottom))!important}
  #tcm-phone-tabs{position:fixed;box-sizing:border-box;bottom:0;left:0;right:0;z-index:95;background:#fdfaf2;
    padding:4px max(8px,env(safe-area-inset-right)) calc(5px + env(safe-area-inset-bottom)) max(8px,env(safe-area-inset-left));
    display:grid;grid-template-columns:repeat(3,1fr);gap:3px;border-top:1px solid #c8c9b9;box-shadow:0 -3px 10px #26342c09}
  #tcm-phone-tabs :is(a,button){appearance:none;display:flex;flex-direction:column;justify-content:center;gap:3px;text-decoration:none;font:600 12px/1.15 system-ui;color:#4d5b51;align-items:center;min-height:50px;margin:0;background:transparent;padding:0;border:none;border-radius:12px}
  #tcm-phone-tabs [aria-current=page]{background:#e7eee1;color:#1b4b36}
  #tcm-phone-tabs button:disabled{opacity:.35}
  #tcm-phone-tabs svg{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
  .shelf-head nav a[href="/podcast/"],.shelf-head nav a[href="/library/"]{display:none}
  `;
  document.head.append(style);
  const root=location.pathname;
  for(const [label,href,shape] of [
    ['Back','','M11 5L4 12L11 19M4 12H20'],
    ['Library','/library/','M4 4V20M9 4V20M14 5L20 19'],
    ['Podcast','/podcast/','M3 15V12A9 9 0 0 1 21 12V15M3 14H7V20H5Q3 20 3 18ZM21 14H17V20H19Q21 20 21 18Z']
  ]) {
    const el=document.createElement(href?'a':'button');
    if(href)el.href=href;
    else {
      el.type='button';
      el.disabled=history.length<=1;
      el.onclick=()=>history.back();
      window.addEventListener('pageshow',()=>{el.disabled=history.length<=1});
    }
    el.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+shape+'"/></svg><span>'+label+'</span>';
    if ((label==='Library' && ['/library/','/library/index.html'].includes(root)) || (label==='Podcast' && root.startsWith('/podcast/'))) el.setAttribute('aria-current','page');
    bar.append(el);
  }
  document.body.append(bar);
  window.addEventListener('pageshow', () => {
    const back = bar.querySelector('button');
    back.disabled = history.length <= 1;
  });

})();
