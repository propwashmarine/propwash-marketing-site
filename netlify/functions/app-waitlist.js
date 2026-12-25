// Saves an email from /app/download/ to the CRM's app list (Leads > App list).
// These people asked for one email when the app is released. They are not
// leads: nothing here creates a lead, sends an email or adds them elsewhere.

const { leadSource } = require("../lib/lead-source");

const WAITLIST_URL = "https://propwash.base44.app/functions/joinAppWaitlist";
const TIMEOUT_MS = 8000; // stay inside Netlify's 10s function limit
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

exports.handler = async (event) => {
  if (event.httpMethod !== "POST") return json(405, { ok: false, error: "Method Not Allowed" });

  let body;
  try {
    body = JSON.parse(event.body || "{}") || {};
  } catch (err) {
    return json(400, { ok: false, error: "Invalid request body." });
  }

  // Honeypot: bots fill hidden fields. Pretend success, write nothing.
  if (typeof body.company === "string" && body.company.trim() !== "") return json(200, { ok: true });

  const email = typeof body.email === "string" ? body.email.trim() : "";
  if (email.length > 200 || !EMAIL_RE.test(email)) {
    return json(400, { ok: false, error: "Please provide a valid email address." });
  }

  try {
    await save(email, leadSource(body.attribution));
  } catch (err) {
    console.error(`app-waitlist: email NOT saved: ${err.message}`);
    return json(502, { ok: false, error: "Could not save your email." });
  }
  return json(200, { ok: true });
};

// Same key and header settings as lead-intake.js.
async function save(email, origin) {
  const apiKey = (process.env.BASE44_API_KEY || "").trim();
  if (!apiKey) throw new Error("BASE44_API_KEY is not configured.");
  const authHeader = process.env.BASE44_AUTH_HEADER || "Authorization";
  const authPrefix = process.env.BASE44_AUTH_PREFIX ?? "Bearer";

  const res = await fetch(WAITLIST_URL, {
    method: "POST",
    headers: {
      [authHeader]: authPrefix ? `${authPrefix} ${apiKey}` : apiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, source: origin.source, source_detail: origin.source_detail }),
    signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`Base44 ${res.status}: ${text.slice(0, 300)}`);
  }
}

function json(statusCode, body) {
  return { statusCode, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}
