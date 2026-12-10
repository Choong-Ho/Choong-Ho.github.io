
(() => {
  'use strict';
  const url = new URL(window.location.href);
  const entries = {
    jk: ['jobkorea', 'resume', 'jobkorea_resume'],
    si: ['saramin', 'resume', 'saramin_resume'],
    ig: ['instagram', 'social', 'instagram_profile'],
    share: ['shared_link', 'link', 'portfolio_share']
  };
  const match = url.hash.match(/^#(jk|si|ig|share)(?:-(finance|mirero|douzone|rowem|rorze|architecture|skills|contact|about|projects))?$/);
  const previous = history.state?.portfolioEntry;
  let entry = null;
  if (match) {
    const values = entries[match[1]];
    entry = { source: values[0], medium: values[1], campaign: values[2] };
    url.hash = match[2] ? '#' + match[2] : '';
  } else if (['utm_source', 'utm_medium', 'utm_campaign'].some(key => url.searchParams.has(key))) {
    entry = {
      source: (url.searchParams.get('utm_source') || '').slice(0, 100),
      medium: (url.searchParams.get('utm_medium') || '').slice(0, 100),
      campaign: (url.searchParams.get('utm_campaign') || '').slice(0, 100)
    };
  } else if (previous && typeof previous.source === 'string') {
    entry = previous;
  }
  for (const key of [...url.searchParams.keys()]) {
    if (key.startsWith('utm_')) url.searchParams.delete(key);
  }
  const remember = () => {
    const state = history.state && typeof history.state === 'object' ? history.state : {};
    history.replaceState({ ...state, ...(entry ? { portfolioEntry: entry } : {}) }, '', url.pathname + url.search + url.hash);
  };
  if (url.href !== window.location.href || entry) remember();
  if (entry) {
    window.addEventListener('hashchange', () => {
      const state = history.state && typeof history.state === 'object' ? history.state : {};
      history.replaceState({ ...state, portfolioEntry: entry }, '', window.location.href);
    });
  }
  const query = new URLSearchParams();
  if (entry?.source) query.set('utm_source', entry.source);
  if (entry?.medium) query.set('utm_medium', entry.medium);
  if (entry?.campaign) query.set('utm_campaign', entry.campaign);
  let connected = false;
  window.PortfolioEntry = Object.freeze({
    campaign: entry ? Object.freeze({ ...entry }) : null,
    connectCounter() {
      if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => window.PortfolioEntry.connectCounter(), { once: true });
        return;
      }
      const counter = window.goatcounter;
      if (connected || typeof counter?.url !== 'function' || typeof counter?.count !== 'function') return;
      connected = true;
      if (query.size) {
        const buildUrl = counter.url;
        counter.url = function(vars) {
          const value = buildUrl.call(counter, vars);
          if (!value) return value;
          const target = new URL(value, window.location.href);
          target.searchParams.set('q', '?' + query.toString());
          return target.href;
        };
      }
      counter.count();
      counter.bind_events?.();
    }
  });
})();
