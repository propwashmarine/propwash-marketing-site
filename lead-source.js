// Remembers how a visitor reached the site so the quote and membership forms
// can send it with the lead. Loaded on every page. Sends nothing by itself.
//
// The latest visit with a known origin wins: a tracked link, an ad click or
// another site. A later visit typed straight into the browser does not erase it.
// netlify/functions/lead-intake.js turns these raw values into a plain label.
(function () {
  var KEY = 'pw_lead_source';
  var KEEP_MS = 90 * 24 * 60 * 60 * 1000;
  var OWN_HOSTS = /(^|\.)(propwashmarine\.com|propwash\.base44\.app)$/;
  var CLICK_IDS = ['gclid', 'gbraid', 'wbraid', 'msclkid', 'ttclid', 'fbclid', 'igshid'];

  function read() {
    try {
      var saved = JSON.parse(localStorage.getItem(KEY));
      return saved && Date.now() - saved.at < KEEP_MS ? saved : null;
    } catch (err) {
      return null;
    }
  }

  function referrerHost() {
    try {
      var host = new URL(document.referrer).hostname.toLowerCase();
      return host === location.hostname || OWN_HOSTS.test(host) ? '' : host;
    } catch (err) {
      return '';
    }
  }

  // Instagram, Facebook and TikTok open links in their own browser and often
  // send no referrer.
  function inAppBrowser() {
    var ua = navigator.userAgent;
    if (/Instagram/.test(ua)) return 'instagram';
    if (/FBAN|FBAV/.test(ua)) return 'facebook';
    if (/musical_ly|BytedanceWebview|TikTok/i.test(ua)) return 'tiktok';
    return '';
  }

  function thisVisit() {
    var params = new URLSearchParams(location.search);
    return {
      utm_source: params.get('utm_source') || '',
      utm_medium: params.get('utm_medium') || '',
      utm_campaign: params.get('utm_campaign') || '',
      click_id: CLICK_IDS.filter(function (name) { return params.get(name); })[0] || '',
      referrer: referrerHost(),
      in_app: inAppBrowser(),
      landing_page: location.pathname,
      at: Date.now()
    };
  }

  var saved = read();
  var visit = thisVisit();
  // The in-app browser is the same on every page, so on its own it must not
  // replace a saved origin while the visitor moves around the site.
  var hasOrigin = visit.utm_source || visit.click_id || visit.referrer;
  var current = hasOrigin || !saved ? visit : saved;
  try { localStorage.setItem(KEY, JSON.stringify(current)); } catch (err) { /* private mode: this page only */ }

  window.pwLeadSource = function () { return current; };
})();
