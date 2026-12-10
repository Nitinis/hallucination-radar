import { useEffect, useState } from "react";
import { useSession } from "./useSession.js";
import Settings from "./components/Settings.jsx";
import ClaimChecker from "./components/ClaimChecker.jsx";
import Search from "./components/Search.jsx";
import ReportDetail from "./components/ReportDetail.jsx";
import ReportForm from "./components/ReportForm.jsx";

const TABS = [
  ["settings", "Settings"],
  ["check", "Look up a claim"],
  ["search", "Search"],
  ["new", "New report"],
  ["mine", "My reports"],
];

export function parseHash(h) {
  const m = /^#\/([a-z]+)(?:\/([A-Za-z0-9_-]{1,64}))?$/.exec(h || "");
  return m ? { page: m[1], id: m[2] } : { page: "settings" };
}

export default function App() {
  const { apiKey } = useSession();
  const [route, setRoute] = useState(() => parseHash(window.location.hash));
  useEffect(() => {
    const on = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const open = (id) => {
    window.location.hash = `#/report/${id}`;
  };
  let body;
  if (route.page === "settings") body = <Settings />;
  else if (!apiKey) body = <p role="alert">Add your API key in Settings first.</p>;
  else if (route.page === "check") body = <ClaimChecker onOpen={open} />;
  else if (route.page === "search") body = <Search onOpen={open} />;
  else if (route.page === "mine") body = <Search mine onOpen={open} />;
  else if (route.page === "new") body = <ReportForm />;
  else if (route.page === "report" && route.id) body = <ReportDetail id={route.id} />;
  else body = <Settings />;

  return (
    <div className="app">
      <header>
        <h1>Hallucination Radar</h1>
        <nav>
          {TABS.map(([p, label]) => (
            <a key={p} href={`#/${p}`} aria-current={route.page === p ? "page" : undefined}>{label}</a>
          ))}
        </nav>
      </header>
      <main>{body}</main>
      <footer className="note">
        Community reports are evidence, not truth. AI confidence is not verification. Only moderator status VERIFIED means a human checked.
      </footer>
    </div>
  );
}
