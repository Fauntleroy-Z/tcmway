// A single, first-party gate. A page must qualify before any Google resources load.
(() => {
  'use strict';
  const script = document.currentScript;
  const id = script.dataset.siteTag;
  const flag = 'ga-disable-' + id;
  const optOut = 'tcmway.analytics.off.v1';
  const qaTab = 'tcmway.analytics.qa.v1';
  // Use a dedicated tab. Strip only recognized markers, preserving UTM and chapter links.
  let marked = false;
  function consumeMarker() {
    const url = new URL(location.href);
    const hash = url.hash === '#tcm-qa';
    const query = url.searchParams.getAll('tcm_internal')
      .some(value => ['owner', 'qa', 'owner_ai'].includes(value));
    if (!hash && !query) return;
    marked = true;
    try {
      sessionStorage.setItem(qaTab, '1');
      if (query) url.searchParams.delete('tcm_internal');
      if (hash) url.hash = '';
      history.replaceState(history.state, '', url.href);
    } catch (_) { /* Keep the marker on this page if tab storage is unavailable. */ }
  }
  consumeMarker();
  function excluded() {
    if (marked || location.origin !== 'https://tcmway.net' ||
        window.__TCMWAY_QA__ === true || window[flag] === true) return true;
    try {
      return localStorage.getItem(optOut) === '1' || sessionStorage.getItem(qaTab) === '1';
    } catch (_) {
      // Can't check a previous choice. Prefer an unmeasured page to an unwanted hit.
      return true;
    }
  }
  function stop() {
    window[flag] = true;
    window.gtag = () => {};
  }
  if (excluded()) { stop(); return; }
  // A choice made in another tab applies to this page too. Resume on next page load.
  window.addEventListener('storage', e => {
    if (e.key === optOut && e.newValue === '1') stop();
  });
  for (const event of ['pageshow', 'hashchange']) {
    window.addEventListener(event, () => { consumeMarker(); if (excluded()) stop(); });
  }

  window.dataLayer = window.dataLayer || [];
  window.gtag = function () {
    if (excluded()) { stop(); return; }
    window.dataLayer.push(arguments);
  };
  const options = {};
  if (script.dataset.experience === 'three-am') {
    // Keep this experience's existing fixed URL and disabled ad features.
    options.allow_google_signals = false;
    options.allow_ad_personalization_signals = false;
    options.page_location = 'https://tcmway.net/experiences/three-am.html';
  } else if (!/[?&]utm_source=/.test(location.search)) {
    const ua = navigator.userAgent || '', ref = document.referrer || '';
    let src = '';
    if (/Instagram/i.test(ua) || /instagram\.com/i.test(ref)) src = 'instagram';
    else if (/(FBAN|FBAV|FB_IAB)/i.test(ua) || /facebook\.com/i.test(ref)) src = 'facebook';
    if (src) {
      options.campaign_source = src;
      options.campaign_medium = 'referral';
      options.campaign_name = 'social_referrer';
    }
  }
  window.gtag('js', new Date());
  window.gtag('config', id, options);
  if (excluded()) { stop(); return; }
  const tag = document.createElement('script');
  tag.async = true;
  tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
  document.head.appendChild(tag);
})();
