import { useState } from "react";
import { useSession } from "../useSession.js";
import { setSession, clearKey, urlWarning, normalizeBaseUrl } from "../session.js";
import { health, describeError } from "../api.js";

export default function Settings() {
  const s = useSession();
  const [baseUrl, setBaseUrl] = useState(s.baseUrl);
  const [apiKey, setApiKey] = useState(s.apiKey);
  const [remember, setRemember] = useState(s.remember);
  const [msg, setMsg] = useState("");
  const warn = urlWarning(baseUrl);

  function save(e) {
    e.preventDefault();
    const n = normalizeBaseUrl(baseUrl);
    if (!n.url) {
      setMsg(n.error);
      return;
    }
    setBaseUrl(n.url);
    setSession({ baseUrl, apiKey, remember });
    setMsg("Saved in memory" + (remember ? " and in this tab's session storage." : "."));
  }

  async function test() {
    if (!normalizeBaseUrl(baseUrl).url) {
      setMsg(warn);
      return;
    }
    setSession({ baseUrl, apiKey, remember });
    try {
      await health();
      setMsg("The backend answered.");
    } catch (err) {
      setMsg(describeError(err));
    }
  }

  return (
    <section>
      <h2>Settings</h2>
      <form onSubmit={save}>
        <label>
          Backend URL
          <input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} autoComplete="off" />
        </label>
        {warn && <p className="warn">{warn}</p>}
        <label>
          API key
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            autoComplete="off"
            spellCheck={false}
          />
        </label>
        <label className="inline">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          Remember the key for this browser tab
        </label>
        <p className="note">
          By default the key lives only in this page's memory and is gone when you reload. If you tick the box, it is
          kept in this tab's session storage until you close the tab. It is never put in local storage or in a URL.
          Anything running in this page can read it, so use a key you can revoke.
        </p>
        <button type="submit">Save</button> <button type="button" onClick={test}>Test connection</button>{" "}
        <button type="button" onClick={() => { clearKey(); setApiKey(""); setRemember(false); setMsg("Key removed."); }}>
          Forget key
        </button>
      </form>
      {msg && <p role="status">{msg}</p>}
    </section>
  );
}
