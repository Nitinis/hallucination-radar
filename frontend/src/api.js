import { getSession, isSafeForKey, normalizeBaseUrl } from "./session.js";

export class ApiFailure extends Error {
  constructor({ status = 0, code = "", message = "", details = [], retryAfter = null, network = false }) {
    super(code || (network ? "network" : "error"));
    this.status = status;
    this.code = code;
    this.serverMessage = message;
    this.details = details;
    this.retryAfter = retryAfter;
    this.network = network;
  }
}

export const NOT_VISIBLE = "Not found, or not visible to you.";

function buildUrl(path, query) {
  const { baseUrl } = getSession();
  const u = new URL(baseUrl + path);
  for (const [k, v] of Object.entries(query || {})) {
    if (v !== undefined && v !== null && String(v).trim() !== "") u.searchParams.set(k, String(v));
  }
  return u.toString();
}

// One wrapper. The key goes only in the Authorization header.
export async function request(path, { method = "GET", body, query, auth = true } = {}) {
  const { apiKey, baseUrl } = getSession();
  if (!normalizeBaseUrl(baseUrl).url) throw new ApiFailure({ code: "bad_url" });
  const headers = { Accept: "application/json" };
  if (auth) {
    if (!apiKey) throw new ApiFailure({ status: 401, code: "no_key" });
    // The key is never attached to plain http, except to this computer.
    if (!isSafeForKey(baseUrl)) throw new ApiFailure({ code: "unsafe_url" });
    headers.Authorization = `Bearer ${apiKey}`;
  }
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
      credentials: "omit",
      referrerPolicy: "no-referrer",
    });
  } catch {
    throw new ApiFailure({ network: true });
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* not json */
  }
  if (!res.ok) {
    const e = (data && data.error) || {};
    throw new ApiFailure({
      status: res.status,
      code: typeof e.code === "string" ? e.code : "",
      message: typeof e.message === "string" ? e.message : "",
      details: Array.isArray(e.details) ? e.details : [],
      retryAfter: res.headers.get("Retry-After"),
    });
  }
  return data;
}

export const health = () => request("/healthz", { auth: false });
export const searchReports = (query) => request("/v1/reports", { query });
export const myReports = (query) => request("/v1/reports/mine", { query });
export const getReport = (id) => request(`/v1/reports/${encodeURIComponent(id)}`);
export const withdrawReport = (id) => request(`/v1/reports/${encodeURIComponent(id)}`, { method: "DELETE" });
export const previewConsent = (draft) => request("/v1/consent/preview", { method: "POST", body: { draft } });
export const submitReport = (consent_token, payload) =>
  request("/v1/reports", { method: "POST", body: { consent_token, payload } });

// Turns a failure into text for the user. `ctx` is "detail", "preview", "submit" or "list".
export function describeError(err, ctx = "list") {
  if (!(err instanceof ApiFailure)) return "Something went wrong.";
  if (err.network) return "Cannot reach the backend. Check the URL in Settings, that it is running, and CORS.";
  const s = err.status;
  const c = err.code;
  if (c === "bad_url") return "The backend URL in Settings is not valid.";
  if (c === "unsafe_url") return "The key was not sent: the backend URL is plain http on another computer. Use https.";
  if (c === "no_key") return "Add your API key in Settings first.";
  if (s === 401) return "The backend did not accept your API key. Check it in Settings.";
  if (s === 403 && c.startsWith("consent_")) {
    const why = {
      consent_required: "A consent token is required.",
      consent_invalid: "The consent token is not valid.",
      consent_expired: "The consent token expired.",
      consent_used: "The consent token was already used.",
      consent_mismatch: "The text changed after the preview.",
    }[c] || "Consent was refused.";
    return `${why} Nothing was sent. Preview again to get a new token.`;
  }
  if (s === 403) return "You are not allowed to do this.";
  if (s === 404) return NOT_VISIBLE;
  if (s === 409) {
    if (c === "report_withdrawn") return "This report was withdrawn.";
    return "Conflict: the report changed or already exists. Reload and try again.";
  }
  if (s === 413) return "The request is too large.";
  if (s === 422) {
    const d = err.details
      .slice(0, 5)
      .map((x) => `${(x.loc || []).filter((p) => p !== "body").join(".")}: ${x.msg}`)
      .join("; ");
    return `The backend refused the input${d ? ` (${d})` : err.code && err.code !== "validation_error" ? ` (${err.code})` : ""}.`;
  }
  if (s === 429) {
    const w = err.retryAfter ? ` Try again in ${err.retryAfter} seconds.` : " Try again soon.";
    return `Too many requests.${w}`;
  }
  if (s === 503) {
    return ctx === "submit"
      ? "The backend was busy. The report may or may not have been stored. Check My reports before you try again."
      : "The backend is busy. Try again.";
  }
  return `The backend returned an error (${s}).`;
}
