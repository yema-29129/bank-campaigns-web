(() => {
  'use strict';

  const rootSelector = '[data-monetization-root], .detail-root > .detail-card';
  const enhanced = new WeakSet();

  const WECHAT_CONFIG = {
    wechatId: 'johnny-yema',
    qrcodeUrl: '/assets/wechat-contact-qr.jpg',
    headline: '免费加入微信社群',
    subtext: '免费加入微信群，及时薅羊毛，每个月最低500元。'
  };

  const MP_CONFIG = {
    name: '羊毛助手Pro',
    qrcodeUrl: '/assets/miniprogram-qr.jpg',
    headline: '微信扫码进「羊毛助手Pro」小程序，方便跳转、及时领取',
    subtext: '手机微信内一键跳转银行立减金与活动入口，随时查名额，方便及时领取不漏毛。'
  };

  let wxModal = null;
  let mpModal = null;

  function ensureStyles() {
    if (document.querySelector('link[href^="/assets/monetization.css"]')) return;
    const styles = document.createElement('link');
    styles.rel = 'stylesheet';
    styles.href = '/assets/monetization.css?v=20261225-ui3';
    document.head.append(styles);
  }

  function preloadQrImagesAndModals() {
    if (!document.body) return;

    if (!wxModal) {
      wxModal = document.createElement('div');
      wxModal.id = 'ymInstantWxModal';
      wxModal.className = 'ym-instant-modal hidden';
      wxModal.setAttribute('aria-hidden', 'true');
      wxModal.innerHTML = `
        <div class="ym-instant-backdrop" data-ym-close-wx="1"></div>
        <div class="ym-instant-dialog" role="dialog" aria-modal="true" aria-label="添加个人微信进羊毛社群">
          <div class="ym-instant-qr-wrap">
            <img src="${WECHAT_CONFIG.qrcodeUrl}" alt="HAIMA_Johnny 个人微信二维码" width="760" height="1086" loading="eager" decoding="sync">
          </div>
          <p class="ym-instant-title">添加微信好友 · 免费进羊毛群</p>
          <p class="ym-instant-hint">微信号：${WECHAT_CONFIG.wechatId}（微信扫一扫，手机端可长按二维码识别）</p>
          <div class="ym-instant-actions">
            <button type="button" class="ym-instant-btn is-primary" data-ym-copy-wx="${WECHAT_CONFIG.wechatId}">复制微信号</button>
            <button type="button" class="ym-instant-btn" data-ym-close-wx="1">关闭</button>
          </div>
        </div>
      `;
      document.body.appendChild(wxModal);
      const img = wxModal.querySelector('img');
      if (img && typeof img.decode === 'function') img.decode().catch(() => {});
    }

    if (!mpModal) {
      mpModal = document.createElement('div');
      mpModal.id = 'ymInstantMpModal';
      mpModal.className = 'ym-instant-modal hidden';
      mpModal.setAttribute('aria-hidden', 'true');
      mpModal.innerHTML = `
        <div class="ym-instant-backdrop" data-ym-close-mp="1"></div>
        <div class="ym-instant-dialog" role="dialog" aria-modal="true" aria-label="羊毛助手Pro微信小程序二维码">
          <div class="ym-instant-qr-wrap">
            <img src="${MP_CONFIG.qrcodeUrl}" alt="羊毛助手Pro微信小程序码" width="320" height="338" loading="eager" decoding="sync">
          </div>
          <p class="ym-instant-title">「${MP_CONFIG.name}」微信小程序</p>
          <p class="ym-instant-hint">微信扫一扫或手机端长按识别，方便一键跳转、及时领取优惠</p>
          <div class="ym-instant-actions">
            <button type="button" class="ym-instant-btn" data-ym-close-mp="1">关闭</button>
          </div>
        </div>
      `;
      document.body.appendChild(mpModal);
      const img = mpModal.querySelector('img');
      if (img && typeof img.decode === 'function') img.decode().catch(() => {});
    }
  }

  function openInstantWxModal() {
    preloadQrImagesAndModals();
    if (!wxModal) return;
    closeInstantMpModal();
    wxModal.classList.remove('hidden');
    wxModal.setAttribute('aria-hidden', 'false');
  }

  function closeInstantWxModal() {
    if (!wxModal) return;
    wxModal.classList.add('hidden');
    wxModal.setAttribute('aria-hidden', 'true');
  }

  function openInstantMpModal() {
    preloadQrImagesAndModals();
    if (!mpModal) return;
    closeInstantWxModal();
    mpModal.classList.remove('hidden');
    mpModal.setAttribute('aria-hidden', 'false');
  }

  function closeInstantMpModal() {
    if (!mpModal) return;
    mpModal.classList.add('hidden');
    mpModal.setAttribute('aria-hidden', 'true');
  }

  async function copyWechatId(button) {
    const text = WECHAT_CONFIG.wechatId;
    let ok = false;
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      try {
        await navigator.clipboard.writeText(text);
        ok = true;
      } catch {
        ok = false;
      }
    }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand('copy');
        ta.remove();
      } catch {
        ok = false;
      }
    }
    if (button) {
      const orig = button.dataset.origLabel || button.textContent;
      button.dataset.origLabel = orig;
      button.textContent = ok ? '已复制 ✓' : text;
      button.classList.add('is-copied');
      setTimeout(() => {
        button.textContent = orig;
        button.classList.remove('is-copied');
      }, 1800);
    }
  }

  function dateKey(raw) {
    const match = String(raw || '').trim().match(/^(\d{4})[-年](\d{1,2})[-月](\d{1,2})日?(?=$|T)/);
    if (!match) return '';
    const [, year, month, day] = match.map(Number);
    const d = new Date(year, month - 1, day);
    if (d.getFullYear() !== year || d.getMonth() !== month - 1 || d.getDate() !== day) return '';
    return [year, String(month).padStart(2, '0'), String(day).padStart(2, '0')].join('-');
  }

  function expiresOn(root) {
    const taggedEnd = root.querySelector('meta[itemprop="endDate"], time[itemprop="endDate"]');
    const explicit = dateKey(root.dataset.monetizationEnd || taggedEnd?.content || taggedEnd?.dateTime);
    if (explicit) return explicit;
    const field = [...root.querySelectorAll('dt')].find(dt => /^(活动时间|活動時間|有效期)$/.test(dt.textContent.trim()));
    const dates = [...(field?.nextElementSibling?.querySelectorAll('time[datetime]') || [])];
    if (dates.length === 2) return dateKey(dates[1].dateTime);
    return '';
  }

  function buildTopWechatCard() {
    const card = document.createElement('aside');
    card.className = 'ym-wx-top';
    card.setAttribute('aria-label', '免费加入微信社群');
    card.innerHTML = `
      <div class="ym-wx-main">
        <div class="ym-wx-head-row">
          <div class="ym-wx-brand">
            <span class="ym-wx-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="currentColor">
                <path d="M8.6 4C4.95 4 2 6.46 2 9.5c0 1.73.96 3.28 2.47 4.29l-.63 1.9 2.2-1.1c.81.26 1.67.41 2.56.41.28 0 .56-.02.83-.05-.18-.53-.28-1.1-.28-1.68 0-3.17 3.06-5.74 6.85-5.74.19 0 .38.01.57.02C15.96 5.48 12.62 4 8.6 4zm-2.2 3.2a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zm4.4 0a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zm5.2 1.55c-3.23 0-5.85 2.16-5.85 4.82 0 2.67 2.62 4.83 5.85 4.83.75 0 1.47-.12 2.13-.34l1.86.93-.53-1.6c1.46-.86 2.39-2.25 2.39-3.82 0-2.66-2.62-4.82-5.85-4.82zm-1.95 2.7a.78.78 0 1 1 0 1.56.78.78 0 0 1 0-1.56zm3.9 0a.78.78 0 1 1 0 1.56.78.78 0 0 1 0-1.56z"/>
              </svg>
            </span>
            <div class="ym-wx-titles">
              <strong>${WECHAT_CONFIG.headline}</strong>
              <span class="ym-wx-id">微信号 ${WECHAT_CONFIG.wechatId}</span>
            </div>
          </div>
          <button type="button" class="ym-wx-copy-btn" data-ym-copy-wx="${WECHAT_CONFIG.wechatId}">复制微信号</button>
        </div>
        <p class="ym-wx-desc">${WECHAT_CONFIG.subtext}</p>
      </div>
      <button type="button" class="ym-qr-trigger" data-ym-open-wx="1" data-mp-position="top_wx" aria-label="查看个人微信二维码">
        <span>查看二维码</span>
        <span class="ym-qr-thumb">
          <img src="${WECHAT_CONFIG.qrcodeUrl}" alt="个人微信二维码" width="60" height="60" loading="eager" decoding="sync">
        </span>
      </button>
    `;
    return card;
  }

  function buildCouponCenterButton() {
    const wrap = document.createElement('div');
    wrap.className = 'ym-coupon-center-wrap';
    wrap.innerHTML = `
      <a class="ym-coupon-center-btn" data-monetization-center href="/coupons.html" target="_blank" rel="noopener noreferrer">
        <span class="ym-coupon-center-left">
          <span class="ym-coupon-center-ico" aria-hidden="true">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
              <path d="M2.5 6.5A1.5 1.5 0 0 1 4 5h12a1.5 1.5 0 0 1 1.5 1.5v1.6a1.9 1.9 0 0 0 0 3.8v1.6A1.5 1.5 0 0 1 16 15H4a1.5 1.5 0 0 1-1.5-1.5v-1.6a1.9 1.9 0 0 0 0-3.8V6.5Z"/>
              <path d="M8 5.5v9" stroke-dasharray="2 2"/>
            </svg>
          </span>
          <span class="ym-coupon-center-copy">
            <span class="ym-coupon-center-title">优惠领券中心</span>
            <span class="ym-coupon-center-tag">外卖 · 打车 · 酒店机票 · 出境叠加券</span>
          </span>
        </span>
        <span class="ym-coupon-center-go">新窗口领券 ↗</span>
      </a>
    `;
    return wrap;
  }

  function buildBottomMpCard() {
    const card = document.createElement('aside');
    card.className = 'ym-mp-bottom';
    card.setAttribute('aria-label', '微信小程序实时领取入口');
    card.innerHTML = `
      <div class="ym-mp-bottom-copy">
        <strong>${MP_CONFIG.headline}</strong>
        <p>${MP_CONFIG.subtext}</p>
      </div>
      <button type="button" class="ym-qr-trigger" data-ym-open-mp="1" data-mp-position="bottom" aria-label="查看羊毛助手Pro小程序二维码">
        <span>查看二维码</span>
        <span class="ym-qr-thumb is-mp-bottom">
          <img src="${MP_CONFIG.qrcodeUrl}" alt="羊毛助手Pro小程序二维码" width="96" height="96" loading="eager" decoding="sync">
        </span>
      </button>
    `;
    return card;
  }

  function findParticipationSection(root) {
    const byId = root.querySelector('#participation');
    if (byId) return byId;
    const headings = root.querySelectorAll('.clean-section h3, .dx-clean-section h2, .detail-section h2');
    for (const h of headings) {
      if (/参与路径|参与方式|怎么领取/.test(h.textContent || '')) {
        return h.closest('section') || h.parentElement;
      }
    }
    return null;
  }

  function findRulesSection(root) {
    const byId = root.querySelector('#offer-details');
    if (byId) return byId;
    const headings = root.querySelectorAll('.clean-section h3, .dx-clean-section h2');
    for (const h of headings) {
      if (/活动规则/.test(h.textContent || '')) {
        return h.closest('section') || h.parentElement;
      }
    }
    return null;
  }

  function positionCouponBoxBelowParticipation(root, box) {
    if (!box) return;
    const participationSection = findParticipationSection(root);
    if (participationSection) {
      if (participationSection.nextElementSibling !== box) {
        participationSection.after(box);
      }
      return;
    }
    const rulesSection = findRulesSection(root);
    if (rulesSection) {
      rulesSection.before(box);
    }
  }

  function ensureCouponBoxOnStaticPage(root, isExpiredItem) {
    if (isExpiredItem) {
      root.querySelector('.jtk-partner-box')?.remove();
      return;
    }
    const existingBox = root.querySelector('.jtk-partner-box');
    const existingLinks = existingBox ? existingBox.querySelectorAll('a[href^="/go/"]').length : 0;
    if (existingLinks >= 3) {
      positionCouponBoxBelowParticipation(root, existingBox);
      return;
    }
    if (!window.JutuikePartner || !Array.isArray(window.CPS_OFFERS) || !window.CPS_OFFERS.length) {
      return;
    }
    const titleText = root.querySelector('.clean-title, .dx-clean-title, .detail-hero h1')?.textContent?.trim() || '';
    const descText = root.querySelector('.clean-desc, .dx-clean-desc, .detail-desc')?.textContent?.trim() || '';
    let regionText = '';
    let channelText = '';
    for (const dt of root.querySelectorAll('dt')) {
      const k = (dt.textContent || '').trim();
      const v = (dt.nextElementSibling?.textContent || '').trim();
      if (/地区/.test(k)) regionText = v;
      if (/渠道|场景/.test(k)) channelText += ' ' + v;
    }
    const relatedAttr = root.querySelector('#participation')?.getAttribute('data-related-coupons') || '';
    const html = window.JutuikePartner.render({
      title: titleText,
      desc: descText,
      region: regionText,
      channel: channelText.trim(),
      relatedCoupons: relatedAttr ? relatedAttr.split(',').filter(Boolean) : []
    });
    if (!html) return;
    const temp = document.createElement('div');
    temp.innerHTML = html;
    const newBox = temp.firstElementChild;
    if (!newBox) return;
    if (existingBox) {
      existingBox.replaceWith(newBox);
    } else {
      (root.querySelector('.detail-main') || root).appendChild(newBox);
    }
    positionCouponBoxBelowParticipation(root, newBox);
  }

  function enhance(root) {
    if (!root || enhanced.has(root)) return;
    const title = root.querySelector('.clean-title, .dx-clean-title, .detail-hero h1');
    if (!title) return;
    enhanced.add(root);

    root.querySelectorAll('[data-open-group-qr], #viewGroupQrBtn').forEach((btn) => {
      btn.textContent = '💬 加微信进群';
      btn.setAttribute('data-ym-open-wx', '1');
    });

    const end = expiresOn(root);
    const now = new Date();
    const todayKey = dateKey(`${now.getFullYear()}-${now.getMonth() + 1}-${now.getDate()}`);
    const isExpiredItem = Boolean(end && todayKey && todayKey > end);
    if (isExpiredItem && !root.querySelector('.ym-expiry-notice')) {
      const notice = document.createElement('aside');
      notice.className = 'ym-expiry-notice';
      notice.innerHTML = `提示：该活动可能已结束（截止时间：${end}）。点击查看 <a href="/" data-expired-redirect="true">本月最新银行优惠汇总</a> 或扫码进 <button type="button" class="ym-mp-text-button" data-ym-open-mp="1" data-mp-position="expired_banner">「${MP_CONFIG.name}」</button> 小程序获取实时可用活动。`;
      title.before(notice);
    }

    // 1. Top: Personal WeChat QR + johnny-yema + exact Mini Program lead-gen copy
    if (!root.querySelector('.ym-wx-top')) {
      title.after(buildTopWechatCard());
    }

    // 2. Above 参与路径: Clean modern 优惠领券中心 card-button (_blank)
    root.querySelectorAll('a.ym-center-link, [data-monetization-center]:not(.ym-coupon-center-btn)').forEach((el) => el.remove());
    if (!root.querySelector('.ym-coupon-center-btn')) {
      const participationSection = findParticipationSection(root) || findRulesSection(root);
      const ctaWrap = buildCouponCenterButton();
      if (participationSection) {
        participationSection.before(ctaWrap);
      } else {
        const kv = root.querySelector('.clean-kv-grid, .dx-clean-kv, .detail-metric-grid');
        if (kv) kv.after(ctaWrap);
        else title.after(ctaWrap);
      }
    }

    // 3. Immediately BELOW 参与路径: 3-6 coupon links box (.jtk-partner-box)
    ensureCouponBoxOnStaticPage(root, isExpiredItem);

    // 4. Bottom: Mini Program QR card (convenient jump & timely claim)
    if (!root.querySelector('.ym-mp-bottom')) {
      const bottomCard = buildBottomMpCard();
      const footAnchor = root.querySelector('#related-activities, .clean-foot, .dx-clean-foot');
      if (footAnchor) {
        footAnchor.before(bottomCard);
      } else {
        (root.querySelector('.detail-main') || root).appendChild(bottomCard);
      }
    }
  }

  function ensureCatalogOnStaticDetail() {
    if (!/^\/activities\/[0-9]+\.html$/.test(location.pathname)) return;
    if (window.JutuikePartner && Array.isArray(window.CPS_OFFERS)) return;
    const s1 = document.createElement('script');
    s1.src = '/assets/cps-catalog.js?v=20261225-ui3';
    s1.onload = () => {
      const s2 = document.createElement('script');
      s2.src = '/assets/jutuike-partner.js?v=20261225-ui3';
      s2.onload = () => {
        document.querySelectorAll(rootSelector).forEach((root) => {
          const end = expiresOn(root);
          const now = new Date();
          const todayKey = dateKey(`${now.getFullYear()}-${now.getMonth() + 1}-${now.getDate()}`);
          ensureCouponBoxOnStaticPage(root, Boolean(end && todayKey && todayKey > end));
        });
      };
      document.head.appendChild(s2);
    };
    document.head.appendChild(s1);
  }

  ensureStyles();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      preloadQrImagesAndModals();
      document.querySelectorAll(rootSelector).forEach(enhance);
      ensureCatalogOnStaticDetail();
    }, { once: true });
  } else {
    preloadQrImagesAndModals();
    document.querySelectorAll(rootSelector).forEach(enhance);
    ensureCatalogOnStaticDetail();
  }

  if (location.pathname === '/' || /\/(index|activity-view|detail)\.html$/.test(location.pathname)) {
    const startObserver = () => {
      if (!document.body) return;
      new MutationObserver((records) => {
        for (const record of records) {
          for (const node of record.addedNodes) {
            if (node.nodeType !== 1) continue;
            if (node.matches(rootSelector)) enhance(node);
            node.querySelectorAll?.(rootSelector).forEach(enhance);
          }
        }
      }).observe(document.body, { childList: true, subtree: true });
    };
    if (document.body) startObserver();
    else document.addEventListener('DOMContentLoaded', startObserver, { once: true });
  }

  document.addEventListener('click', (event) => {
    const copyBtn = event.target.closest('[data-ym-copy-wx]');
    if (copyBtn) {
      event.preventDefault();
      event.stopPropagation();
      void copyWechatId(copyBtn);
      return;
    }
    const wxTrigger = event.target.closest('[data-ym-open-wx], [data-open-group-qr], #viewGroupQrBtn');
    if (wxTrigger) {
      event.preventDefault();
      event.stopPropagation();
      openInstantWxModal();
      return;
    }
    const mpTrigger = event.target.closest('[data-ym-open-mp]');
    if (mpTrigger) {
      event.preventDefault();
      event.stopPropagation();
      openInstantMpModal();
      return;
    }
    if (event.target.closest('[data-ym-close-wx]')) {
      event.preventDefault();
      event.stopPropagation();
      closeInstantWxModal();
      return;
    }
    if (event.target.closest('[data-ym-close-mp]')) {
      event.preventDefault();
      event.stopPropagation();
      closeInstantMpModal();
    }
  }, true);

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    if (wxModal && !wxModal.classList.contains('hidden')) {
      event.preventDefault();
      event.stopPropagation();
      closeInstantWxModal();
    } else if (mpModal && !mpModal.classList.contains('hidden')) {
      event.preventDefault();
      event.stopPropagation();
      closeInstantMpModal();
    }
  }, true);
})();
