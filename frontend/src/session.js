// Holds the backend URL and API key in memory only.
// The key is never written to localStorage, never put in a URL and never logged.
// Opt-in: "remember for this tab" stores it in sessionStorage (cleared when the tab closes).
const KEY_SLOT = "halradar.session.key";
const DEFAULT_URL = import.meta.env.VITE_HALRADAR_API_URL || "http://127.0.0.1:8000";

let state = { baseUrl: DEFAULT_URL, apiKey: "", remember: false };
const listeners = new Set();

function load() {
  try {
    const k = sessionStorage.getItem(KEY_SLOT);
    if (k) state = { ...state, apiKey: k, remember: true };
  } catch {
    /* storage blocked: stay in memory */
  }
}
load();

export function getSession() {
  return state;
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function emit() {
  listeners.forEach((f) => f());
}

export function setSession({ baseUrl, apiKey, remember }) {
  const checked = normalizeBaseUrl(baseUrl);
  state = { baseUrl: checked.url || baseUrl.trim(), apiKey: apiKey.trim(), remember: !!remember };
  try {
    if (state.remember && state.apiKey) sessionStorage.setItem(KEY_SLOT, state.apiKey);
    else sessionStorage.removeItem(KEY_SLOT);
  } catch {
    /* ignore */
  }
  emit();
}

export function clearKey() {
  setSession({ ...state, apiKey: "", remember: false });
}

export function resetSession() {
  state = { baseUrl: DEFAULT_URL, apiKey: "", remember: false };
  try {
    sessionStorage.removeItem(KEY_SLOT);
  } catch {
    /* ignore */
  }
  emit();
}

const LOOPBACK = ["localhost", "127.0.0.1", "[::1]"];

// Accepts only http(s) URLs without credentials, query or hash. Returns { url } or { error }.
export function normalizeBaseUrl(raw) {
  let u;
  try {
    u = new URL(String(raw).trim());
  } catch {
    return { error: "This is not a valid URL." };
  }
  if (u.protocol !== "http:" && u.protocol !== "https:") return { error: "Use an http or https URL." };
  if (u.username || u.password) return { error: "The URL must not contain a user name or password." };
  if (u.search || u.hash) return { error: "The URL must not contain a query or a hash." };
  return { url: (u.origin + u.pathname).replace(/\/+$/, "") };
}

// The key may only travel over https, or over http to this computer.
export function isSafeForKey(url) {
  const n = normalizeBaseUrl(url);
  if (!n.url) return false;
  const u = new URL(n.url);
  return u.protocol === "https:" || LOOPBACK.includes(u.hostname);
}

export function urlWarning(url) {
  const n = normalizeBaseUrl(url);
  if (n.error) return n.error;
  if (!isSafeForKey(n.url)) return "This URL is not https. The key will not be sent to it.";
  return "";
}