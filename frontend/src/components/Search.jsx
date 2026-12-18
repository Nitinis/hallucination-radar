import { useRef, useState } from "react";
import { searchReports, myReports, describeError } from "../api.js";
import { ReportCard } from "./Report.jsx";

const PAGE = 20;
const MOD = ["", "PENDING", "POTENTIAL", "VERIFIED", "REJECTED"];
const AI = ["", "POTENTIAL_HALLUCINATION", "VERIFIED_INFORMATION", "INSUFFICIENT_EVIDENCE", "CONFIRMED_HALLUCINATION"];

export default function Search({ mine = false, onOpen }) {
  const [f, setF] = useState({ q: "", library: "", language: "", version: "", moderation_status: "", ai_verdict: "" });
  const [page, setPage] = useState(null);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const applied = useRef(f); // filters of the search that made the current page

  async function run(off, filters = applied.current) {
    applied.current = filters;
    setBusy(true);
    setError("");
    try {
      const data = mine
        ? await myReports({ limit: PAGE, offset: off })
        : await searchReports({ ...filters, limit: PAGE, offset: off });
      setPage(data);
      setOffset(off);
    } catch (e) {
      setPage(null);
      setError(describeError(e, "list"));
    } finally {
      setBusy(false);
    }
  }

  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  return (
    <section>
      <h2>{mine ? "My reports" : "Search reports"}</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(0, f);
        }}
      >
        {!mine && (
          <>
            <label>Text<input value={f.q} onChange={set("q")} maxLength={200} /></label>
            <label>Library<input value={f.library} onChange={set("library")} maxLength={128} /></label>
            <label>Language<input value={f.language} onChange={set("language")} maxLength={32} /></label>
            <label>Version<input value={f.version} onChange={set("version")} maxLength={64} /></label>
            <label>
              Moderator status
              <select value={f.moderation_status} onChange={set("moderation_status")}>
                {MOD.map((m) => <option key={m} value={m}>{m || "any"}</option>)}
              </select>
            </label>
            <label>
              AI verdict (not proof)
              <select value={f.ai_verdict} onChange={set("ai_verdict")}>
                {AI.map((m) => <option key={m} value={m}>{m || "any"}</option>)}
              </select>
            </label>
          </>
        )}
        <button type="submit" disabled={busy}>{mine ? "Load" : "Search"}</button>
      </form>
      {error && <p role="alert" className="warn">{error}</p>}
      {page && (
        <>
          <p>
            {page.total} report(s). Showing {page.items.length === 0 ? 0 : page.offset + 1} to{" "}
            {page.offset + page.items.length}.
          </p>
          {page.items.map((r) => <ReportCard key={r.id} report={r} onOpen={onOpen} />)}
          <button disabled={busy || offset === 0} onClick={() => run(Math.max(0, offset - PAGE))}>Previous</button>{" "}
          <button disabled={busy || offset + PAGE >= page.total} onClick={() => run(offset + PAGE)}>Next</button>
        </>
      )}
    </section>
  );
}
