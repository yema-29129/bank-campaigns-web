(() => {
  const openMenuSelector = '.site-topic-menu[open]';

  document.addEventListener('click', (event) => {
    document.querySelectorAll(openMenuSelector).forEach((menu) => {
      if (!menu.contains(event.target)) menu.open = false;
    });
  });

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    const menu = document.querySelector(openMenuSelector);
    if (!menu) return;
    menu.open = false;
    menu.querySelector('summary').focus();
    event.stopPropagation();
  }, true);
})();


// Previously published bank activity pages share this deferred script.
if (/^\/activities\/[0-9]+\.html$/.test(location.pathname) && !document.querySelector('script[src^="/assets/monetization.js"]')) {
  const script = document.createElement('script');
  script.src = '/assets/monetization.js?v=20261225-ux1';
  document.head.append(script);
}
