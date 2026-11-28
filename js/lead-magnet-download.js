(function () {
  const link = document.getElementById('download-pdf');
  if (!link) return;

  link.addEventListener('click', () => {
    if (typeof gtag !== 'function') return;

    gtag('event', 'lead_magnet_download', {
      page_path: window.location.pathname,
      file_name: link.pathname.split('/').pop(),
      link_url: link.href
    });
  });
})();
