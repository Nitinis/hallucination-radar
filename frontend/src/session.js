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
  state = { baseUrl: baseUrl.trim().replace(/\/+$/, ""), apiKey: apiKey.trim(), remember: !!remember };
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
  emit();
}

// A key sent over plain http to a non-local host can be read on the network.
export function urlWarning(url) {
  let u;
  try {
    u = new URL(url);
  } catch {
    return "This is not a valid URL.";
  }
  if (u.protocol !== "http:" && u.protocol !== "https:") return "Use an http or https URL.";
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(u.hostname);
  if (u.protocol === "http:" && !local) return "This URL is not https. Your API key would travel unencrypted.";
  return "";
}
