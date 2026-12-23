'use client';

import { useLayoutEffect } from 'react';

function loadScript(src) {
  const promises = (window.__eaglebytesScriptPromises ||= new Map());
  if (promises.has(src)) return promises.get(src);

  const promise = new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    script.async = false;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Could not load ${src}`));
    document.body.append(script);
  });
  promises.set(src, promise);
  return promise;
}

function initializeAnalytics(gtmId, servicePages) {
  window.GTM_ID = gtmId;
  window.SERVICE_DETAIL_PAGES = servicePages;
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function gtag() {
    window.dataLayer.push(arguments);
  };
  window.gtag('consent', 'default', {
    analytics_storage: 'denied',
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied'
  });
  window.gtag('js', new Date());
  window.loadTagManager = function loadTagManager() {
    if (window.__gtmStarted || !gtmId) return;
    window.__gtmStarted = true;
    window.dataLayer.push({ 'gtm.start': Date.now(), event: 'gtm.js' });
    const script = document.createElement('script');
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtm.js?id=${encodeURIComponent(gtmId)}`;
    document.head.append(script);
  };
}

export default function SitePageEffects({ page, scripts, servicePages, gtmId, initialProject }) {
  useLayoutEffect(() => {
    const { body } = document;
    if (initialProject) window.EAGLEBYTES_INITIAL_PROJECT = initialProject;
    if (page.bodyAttrs['data-page']) body.dataset.page = page.bodyAttrs['data-page'];
    else delete body.dataset.page;
    if (page.bodyAttrs['data-hero']) body.setAttribute('data-hero', '');
    else body.removeAttribute('data-hero');
    if (page.bodyAttrs.class) body.className = page.bodyAttrs.class;
    else body.removeAttribute('class');

    initializeAnalytics(gtmId, servicePages);
    let active = true;
    async function boot() {
      try {
        for (const src of scripts) {
          await loadScript(src);
          if (!active) return;
        }
      } catch (error) {
        console.error('Website scripts could not be loaded:', error);
        const status = document.createElement('p');
        status.className = 'legacy-script-error';
        status.setAttribute('role', 'alert');
        status.textContent = 'Some interactive features could not be loaded. Please reload the page.';
        document.body.append(status);
      }
    }
    void boot();
    return () => {
      active = false;
      if (initialProject) delete window.EAGLEBYTES_INITIAL_PROJECT;
    };
  }, [gtmId, initialProject, page, scripts, servicePages]);

  return null;
}
