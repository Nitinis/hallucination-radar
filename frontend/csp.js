// Builds the connect-src part of the Content-Security-Policy.
// 'self' plus the local dev backend plus the one origin in VITE_HALRADAR_API_URL (read at build time).
// To use another backend: set VITE_HALRADAR_API_URL to it and build again.
export const LOCAL_BACKENDS = ["http://127.0.0.1:8000", "http://localhost:8000"];

export function connectSrc(apiUrl) {
  const out = ["'self'", ...LOCAL_BACKENDS];
  if (apiUrl) {
    let u;
    try {
      u = new URL(apiUrl);
    } catch {
      throw new Error("VITE_HALRADAR_API_URL is not a valid URL");
    }
    if (u.protocol !== "http:" && u.protocol !== "https:") throw new Error("VITE_HALRADAR_API_URL must be http(s)");
    if (!out.includes(u.origin)) out.push(u.origin);
  }
  return out.join(" ");
}

export function cspPlugin(apiUrl) {
  return {
    name: "halradar-csp",
    transformIndexHtml: (html) => html.replace("__CONNECT_SRC__", connectSrc(apiUrl)),
  };
}
