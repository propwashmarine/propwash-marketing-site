// Turns what lead-source.js saw in the browser into what the CRM stores.
// `source` must be one of the CRM's Lead.source options; `source_detail` is the
// plain label Jack reads on the lead, such as "Instagram bio" or "Google search".
// Everything here comes from the visitor's browser, so nothing is trusted.

// utm_source value -> [CRM source, name]
const TAGGED = {
  instagram: ["Instagram", "Instagram"],
  facebook: ["Facebook", "Facebook"],
  google: ["Google", "Google"],
  nextdoor: ["Next Door", "Nextdoor"],
  yelp: ["Yelp", "Yelp"],
  tiktok: ["Other", "TikTok"],
  youtube: ["Other", "YouTube"],
  linkedin: ["Other", "LinkedIn"],
  email: ["Other", "Email"],
  "business-card": ["In-Person", "Business card"],
  "referral-card": ["Referral", "Referral card"],
  truck: ["In-Person", "Truck"],
  "boat-show": ["Event", "Boat show"],
  "dock-mail": ["Other", "Dock mailer"],
  "door-hanger": ["In-Person", "Door hanger"],
  rebook_nudge: ["Repeat Customer", "Rebook reminder"],
};
// ig, fb, msg and an are what Meta fills in for {{site_source_name}} on an ad.
const TAG_ALIASES = {
  ig: "instagram", fb: "facebook", msg: "facebook", an: "facebook", "next-door": "nextdoor", yt: "youtube", tt: "tiktok",
};

// Referring site -> [CRM source, label]. First match wins.
const REFERRERS = [
  [/^mail\.google\.com$|^outlook\.|^mail\.yahoo\.com$|^com\.google\.android\.gm$/, "Other", "Email link"],
  [/^gemini\.google\.com$/, "Other", "Gemini"],
  [/^maps\.google\.|^com\.google\.android\.apps\.maps$/, "Google", "Google Maps"],
  [/(^|\.)google\.[a-z.]+$|^com\.google\.android\.googlequicksearchbox$/, "Google", "Google search"],
  [/(^|\.)bing\.com$/, "Other", "Bing search"],
  [/(^|\.)duckduckgo\.com$/, "Other", "DuckDuckGo search"],
  [/(^|\.)yahoo\.com$/, "Other", "Yahoo search"],
  [/(^|\.)(chatgpt|openai)\.com$/, "Other", "ChatGPT"],
  [/(^|\.)perplexity\.ai$/, "Other", "Perplexity"],
  [/(^|\.)claude\.ai$/, "Other", "Claude"],
  [/(^|\.)instagram\.com$|^com\.instagram\./, "Instagram", "Instagram"],
  [/(^|\.)(facebook\.com|fb\.com|messenger\.com)$|^com\.facebook\./, "Facebook", "Facebook"],
  [/(^|\.)nextdoor\.com$/, "Next Door", "Nextdoor"],
  [/(^|\.)yelp\.com$/, "Yelp", "Yelp"],
  [/(^|\.)tiktok\.com$/, "Other", "TikTok"],
  [/(^|\.)(youtube\.com|youtu\.be)$/, "Other", "YouTube"],
  [/(^|\.)(linkedin\.com|lnkd\.in)$/, "Other", "LinkedIn"],
];

const AD_CLICKS = {
  gclid: ["Google", "Google ad"],
  gbraid: ["Google", "Google ad"],
  wbraid: ["Google", "Google ad"],
  msclkid: ["Other", "Bing ad"],
  ttclid: ["Other", "TikTok ad"],
};
// Printed pieces whose utm_campaign is a street or batch code.
const CODED = ["dock-mail", "door-hanger"];
const PAID_MEDIUM = /^(cpc|ppc|paid|paid[-_]social|ads?)$/;

// Form answers the CRM spells differently or has no option for.
const ANSWERS = { Nextdoor: "Next Door", TikTok: "Other", Marina: "Other" };

const text = (value, max) => (typeof value === "string" ? value.trim().slice(0, max) : "");
const words = (value) => value.replace(/[-_+]+/g, " ").trim();
const sentence = (value) => value.charAt(0).toUpperCase() + value.slice(1);

// The tracked origin, or null when the visitor came directly.
function trackedOrigin(a) {
  if (a.utm_source) {
    const key = a.utm_source.toLowerCase();
    const name = TAG_ALIASES[key] || key;
    const [source, label] = Object.hasOwn(TAGGED, name) ? TAGGED[name] : ["Other", sentence(words(a.utm_source))];
    // A dock code is an identifier, so its dash stays: "Dock mailer BOCA-12".
    const campaign = CODED.includes(name) ? a.utm_campaign.toUpperCase() : words(a.utm_campaign);
    // The CRM's lead results give "Instagram ad" its own row, so keep this shape.
    if (PAID_MEDIUM.test(a.utm_medium.toLowerCase())) {
      return { source, detail: [`${label} ad`, campaign].filter(Boolean).join(" · ") };
    }
    return { source, detail: [label, campaign].filter(Boolean).join(" ") };
  }
  if (Object.hasOwn(AD_CLICKS, a.click_id)) {
    const [source, detail] = AD_CLICKS[a.click_id];
    return { source, detail };
  }
  if (a.referrer) {
    const hit = REFERRERS.find(([pattern]) => pattern.test(a.referrer));
    return hit ? { source: hit[1], detail: hit[2] } : { source: "Other", detail: `Link on ${a.referrer.replace(/^www\./, "")}` };
  }
  const app = a.in_app || { igshid: "instagram", fbclid: "facebook" }[a.click_id] || "";
  if (Object.hasOwn(TAGGED, app)) return { source: TAGGED[app][0], detail: TAGGED[app][1] };
  return null;
}

const FIELDS = {
  utm_source: 100, utm_medium: 100, utm_campaign: 100, click_id: 20, referrer: 200, in_app: 20, landing_page: 200,
};

// What the visitor did wins over what they picked in "How did you hear about
// us?", except a referral, which no link can show. Their answer is also kept
// in the lead's notes.
function leadSource(attribution, answer) {
  const raw = attribution && typeof attribution === "object" ? attribution : null;
  const a = {};
  for (const [field, max] of Object.entries(FIELDS)) {
    const value = text(raw && raw[field], max);
    // An ad preview can leave Meta's {{campaign.name}} unfilled.
    a[field] = value.includes("{{") ? "" : value;
  }

  const said = text(answer, 50);
  const tracked = trackedOrigin(a);
  const source = said === "Referral" ? said : tracked ? tracked.source : ANSWERS[said] || said || "Website";
  return {
    source,
    source_detail: tracked ? tracked.detail : raw ? "Direct visit" : "",
    utm_source: a.utm_source,
    utm_medium: a.utm_medium,
    utm_campaign: a.utm_campaign,
    landing_page: a.landing_page,
    // Dock mailer and door hanger codes, so the CRM ties the lead to its batch.
    referral_code: CODED.includes(a.utm_source) ? a.utm_campaign : "",
  };
}

module.exports = { leadSource };
