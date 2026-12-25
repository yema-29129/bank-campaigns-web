(() => {
  const rootSelector = '[data-monetization-root], .detail-root > .detail-card';
  const pathSlug = /^\/go\/[a-z0-9]+(?:-[a-z0-9]+)*$/;
  const localImage = /^\/[a-zA-Z0-9_./-]+\.(png|jpe?g|webp)$/i;
  const pending = new WeakSet();
  let settings;
  let qrDialog;
  let qrInvoker;
  let routeRegistry;
  const evergreenCategories = new Set(["waimai", "dache", "travel", "creditcard"]);

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function dateKey(raw) {
    const match = String(raw || '').trim().match(/^(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?(?=$|T)/);
    if (!match) return '';
    const [, year, month, day] = match.map(Number);
    const date = new Date(year, month - 1, day);
    if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return '';
    return [year, String(month).padStart(2, '0'), String(day).padStart(2, '0')].join('-');
  }

  function expiresOn(root) {
    const taggedEnd = root.querySelector('meta[itemprop="endDate"], time[itemprop="endDate"]');
    const explicit = dateKey(root.dataset.monetizationEnd || taggedEnd?.content || taggedEnd?.dateTime);
    if (explicit) return explicit;
    const field = [...root.querySelectorAll('dt')].find(dt => /^(活动时间|活動時間|有效期)$/.test(dt.textContent.trim()));
    const dates = [...(field?.nextElementSibling?.querySelectorAll('time[datetime]') || [])];
    if (dates.length === 2) return dateKey(dates[1].dateTime);
    const rules = root.querySelector('#offer-details')?.textContent || '';
    const matches = [...rules.matchAll(/(?:活动|活動)(?:截止[日期时间時間]*|结束[日期时间]*|結束[日期時間]*|有效期至)[：:\s]*(\d{4}[-年]\d{1,2}[-月]\d{1,2}日?)/g)]
      .map(match => dateKey(match[1])).filter(Boolean);
    const unique = [...new Set(matches)];
    return unique.length === 1 ? unique[0] : '';
  }

  function track(event, action) {
    if (!event.isTrusted || document.documentElement.dataset.analyticsLoaded !== 'true' ||
        typeof window.gtag !== 'function') return;
    try {
      if (localStorage.getItem('yangmao_privacy_choice_v1') !== 'analytics') return;
    } catch {
      return;
    }
    const params = { page_path: location.pathname };
    if (action.dataset.mpPosition) {
      window.gtag('event', 'cta_miniprogram_interact', { ...params, position: action.dataset.mpPosition });
    } else if (action.dataset.cpsCategory) {
      window.gtag('event', 'cta_cps_click', { ...params, cps_category: action.dataset.cpsCategory, cps_title: action.dataset.cpsTitle });
    } else {
      window.gtag('event', 'expired_redirect_click', params);
    }
  }

  function link(text, url, className) {
    const node = element('a', text, className);
    node.href = url;
    return node;
  }

  function qrGraphic(config, size) {
    const frame = element('span', '', 'ym-mp-code');
    frame.style.setProperty('--ym-qr-size', size + 'px');
    const fallback = element('span', '二维码待更新', 'ym-qr-fallback');
    frame.append(fallback);
    if (!localImage.test(config.qrcodeUrl || '') || config.qrcodeUrl.startsWith('//')) return frame;
    const image = element('img');
    image.alt = config.name + '小程序二维码';
    image.width = size;
    image.height = size;
    image.loading = size === 56 ? 'eager' : 'lazy';
    image.decoding = 'async';
    image.hidden = true;
    image.addEventListener('load', () => { image.hidden = false; fallback.hidden = true; }, { once: true });
    image.src = config.qrcodeUrl;
    frame.append(image);
    return frame;
  }

  function showQr(config, invoker) {
    qrInvoker = invoker;
    if (!qrDialog) {
      qrDialog = element('dialog', '', 'ym-qr-dialog');
      qrDialog.setAttribute('aria-label', config.name + '小程序二维码');
      qrDialog.addEventListener("click", event => event.stopPropagation());
      const top = element('div', '', 'ym-qr-dialog-head');
      const close = element('button', '关闭', 'ghost-btn');
      close.type = 'button';
      close.addEventListener('click', () => qrDialog.close());
      top.append(element('strong', config.name), close);
      qrDialog.append(top, qrGraphic(config, 224), element('p', '微信扫一扫进入小程序'));
      qrDialog.addEventListener("close", () => { if (qrInvoker?.isConnected) qrInvoker.focus(); });
      document.body.append(qrDialog);
    }
    if (!qrDialog.open) qrDialog.show();
  }

  function qrButton(config, position, size, label) {
    const button = element('button', label, size ? 'ym-mp-button' : 'ym-mp-text-button');
    button.type = 'button';
    button.dataset.mpPosition = position;
    button.setAttribute('aria-label', '查看' + config.name + '二维码');
    if (size) button.append(qrGraphic(config, size));
    button.addEventListener('click', () => showQr(config, button));
    return button;
  }

  function insertExpired(root, title, config) {
    const end = expiresOn(root);
    const today = new Date();
    const localDay = dateKey(`${today.getFullYear()}-${today.getMonth() + 1}-${today.getDate()}`);
    if (!end || localDay <= end) return;
    const notice = element('aside', `提示：该活动可能已结束（截止时间：${end}）。点击查看 `, 'ym-expiry-notice');
    const latest = link('本月最新银行优惠汇总', '/');
    latest.dataset.expiredRedirect = 'true';
    notice.append(latest, ' 或扫码进 ', qrButton(config, 'expired_banner', 0, `「${config.name}」`), ' 小程序获取实时可用活动。');
    title.before(notice);
    root.querySelector('.jtk-partner-box')?.remove();
  }

  async function addEvergreen(container, entries) {
    const filled = (Array.isArray(entries) ? entries : []).filter(item =>
      evergreenCategories.has(item.category) && String(item.url || '').trim());
    if (!filled.length) return;
    routeRegistry ??= fetch('/assets/cps-routes.json', { cache: 'no-cache' })
      .then(response => response.ok ? response.json() : null).catch(() => null);
    const registry = (await routeRegistry)?.routes || {};
    const items = filled.flatMap(item => {
      const url = item.url.trim();
      const route = pathSlug.test(url) ? url : '/go/evergreen-' + item.category;
      const registered = registry[route.slice(4)];
      if (!registered || (route !== url && registered.url !== url)) return [];
      return [{ ...item, route }];
    });
    if (!items.length || !container.isConnected) return;
    const section = element('section', '', 'ym-evergreen');
    section.append(element('h3', '今日顺手省 · 每日必领优惠'), element('p', '通过推广链接完成符合条件的交易，本站可能获得佣金。'));
    const grid = element('div', '', 'ym-evergreen-grid');
    for (const item of items) {
      const card = link('', item.route, 'ym-evergreen-card');
      card.target = '_blank';
      card.rel = 'noopener noreferrer sponsored nofollow';
      card.dataset.cpsCategory = item.category;
      card.dataset.cpsTitle = item.title;
      card.append(element('strong', item.title), element('span', item.badge, 'ym-evergreen-badge'), element('p', item.subtitle));
      grid.append(card);
    }
    section.append(grid);
    container.append(section);
  }

  async function enhance(root) {
    if (!root || pending.has(root)) return;
    const title = root.querySelector('.clean-title, .dx-clean-title, .detail-hero h1');
    if (!title) return;
    pending.add(root);
    const after = root.querySelector('#related-activities, .clean-foot, .dx-clean-foot');
    root.querySelectorAll('.jtk-partner-box a[href="/coupons.html"]').forEach(node => node.remove());
    const wrapper = element('div', '', 'ym-monetization');
    if (!root.querySelector('[data-monetization-center]')) {
      const nav = link('领券中心', '/coupons.html', 'ym-center-link ghost-btn');
      nav.setAttribute('data-monetization-center', '');
      wrapper.append(nav);
    }
    const center = root.querySelector("[data-monetization-center]");
    if (center) center.after(wrapper);
    else if (after) after.before(wrapper);
    else (root.querySelector('.detail-main') || root).append(wrapper);
    settings ??= fetch('/config/monetization.json', { cache: 'no-cache' })
      .then(response => response.ok ? response.json() : null).catch(() => null);
    const data = await settings;
    if (!data?.miniprogram || !root.isConnected) return;
    const config = data.miniprogram;
    insertExpired(root, title, config);
    const top = element('aside', '', 'ym-mp-top');
    top.append(element('span', `扫码进「${config.name}」小程序，开启每日立减金提醒`),
      qrButton(config, 'top', 56, '查看二维码'));
    title.after(top);
    const bottom = element('aside', '', 'ym-mp-bottom');
    const text = element('div');
    text.append(element('strong', config.headline), element('p', config.subtext));
    bottom.append(text, qrButton(config, 'bottom', 136, '查看二维码'));
    wrapper.append(bottom);
    addEvergreen(wrapper, data.evergreenCpsList);
  }

  const styles = element('link');
  styles.rel = 'stylesheet';
  styles.href = '/assets/monetization.css?v=20261225-1';
  document.head.append(styles);
  document.querySelectorAll(rootSelector).forEach(enhance);
  if (location.pathname === '/' || /\/(index|activity-view|detail)\.html$/.test(location.pathname)) {
    new MutationObserver(records => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node.nodeType !== 1) continue;
          if (node.matches(rootSelector)) enhance(node);
          node.querySelectorAll(rootSelector).forEach(enhance);
        }
      }
    }).observe(document.body, { childList: true, subtree: true });
  }
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || !qrDialog?.open) return;
    event.preventDefault();
    event.stopPropagation();
    qrDialog.close();
  }, true);
  document.addEventListener('click', event => {
    const action = event.target.closest('[data-mp-position], [data-cps-category], [data-expired-redirect]');
    if (action) track(event, action);
  });
})();
