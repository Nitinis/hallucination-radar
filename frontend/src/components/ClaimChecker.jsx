import { useState } from "react";
import { searchReports, describeError } from "../api.js";
import { ReportCard } from "./Report.jsx";

// There is no backend check endpoint. This page only lists matching community reports.
// It does NOT decide a verdict. The decision rule lives in the MCP server (check_claim).
export const CHECKER_NOTICE =
  "This page does not decide if a claim is true. It lists community reports that contain your text. " +
  "No report does not mean the claim is false.";

export default function ClaimChecker({ onOpen }) {
  const [claim, setClaim] = useState("");
  const [library, setLibrary] = useState("");
  const [version, setVersion] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function look(e) {
    e.preventDefault();
    if (!claim.trim()) return;
    setBusy(true);
    setError("");
    try {
      setResult(await searchReports({ q: claim.trim().slice(0, 200), library, version, limit: 20 }));
    } catch (err) {
      setResult(null);
      setError(describeError(err, "list"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>Look up a claim</h2>
      <p className="note">{CHECKER_NOTICE}</p>
      <form onSubmit={look}>
        <label>Claim or keywords<input value={claim} onChange={(e) => setClaim(e.target.value)} maxLength={200} /></label>
        <label>Library (optional)<input value={library} onChange={(e) => setLibrary(e.target.value)} maxLength={128} /></label>
        <label>Version (optional)<input value={version} onChange={(e) => setVersion(e.target.value)} maxLength={64} /></label>
        <button type="submit" disabled={busy}>Look up</button>
      </form>
      {error && <p role="alert" className="warn">{error}</p>}
      {result && result.items.length === 0 && (
        <p role="status" data-testid="no-match">
          No matching report found: INSUFFICIENT_EVIDENCE. No report does not mean the claim is false. Search matches
          the words inside reports, so try shorter keywords.
        </p>
      )}
      {result && result.items.length > 0 && (
        <>
          <p>{result.total} matching report(s). Check each moderator status. Only VERIFIED means a moderator checked it.</p>
          {result.items.map((r) => <ReportCard key={r.id} report={r} onOpen={onOpen} />)}
        </>
      )}
    </section>
  );
}
