import { useEffect, useRef, useState } from "react";
import { previewConsent, submitReport, describeError } from "../api.js";
import { ReportBody } from "./Report.jsx";

const EMPTY = {
  claim: "", wrong_fact: "", correct_fact: "", summary: "", library: "", language: "", library_version: "",
  tool_name: "", model_name: "", visibility: "private", ai_verdict: "INSUFFICIENT_EVIDENCE", ai_confidence: "",
};
const VERDICTS = ["INSUFFICIENT_EVIDENCE", "POTENTIAL_HALLUCINATION", "VERIFIED_INFORMATION"]; // never CONFIRMED
const KINDS = ["docs", "changelog", "registry", "repro"];
const TEXT_FIELDS = [
  ["claim", "Claim (the false statement)", true],
  ["summary", "Summary (what is wrong, what is right)", true],
  ["wrong_fact", "Wrong fact"],
  ["correct_fact", "Correct fact"],
  ["library", "Library"],
  ["library_version", "Library version"],
  ["language", "Language"],
  ["tool_name", "Tool name"],
  ["model_name", "Model name"],
];

export function buildDraft(f, evidence) {
  const d = {};
  for (const [k] of TEXT_FIELDS) if (f[k].trim()) d[k] = f[k].trim();
  d.visibility = f.visibility;
  d.ai_verdict = f.ai_verdict;
  if (String(f.ai_confidence).trim() !== "") d.ai_confidence = Number(f.ai_confidence);
  const ev = evidence.filter((e) => e.url.trim()).map((e) => ({ url: e.url.trim(), kind: e.kind, ...(e.note.trim() ? { note: e.note.trim() } : {}) }));
  if (ev.length) d.evidence = ev;
  return d;
}

export default function ReportForm({ onDone }) {
  const [f, setF] = useState(EMPTY);
  const [evidence, setEvidence] = useState([]);
  const [preview, setPreview] = useState(null); // holds the consent token: component memory only
  const [agree, setAgree] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const draftVersion = useRef(0); // bumped on every edit; a preview for an older draft is ignored

  function dropPreview() {
    draftVersion.current += 1;
    setPreview(null);
    setAgree(false);
  }

  // The token is dropped when it expires, and when this page is left.
  useEffect(() => {
    if (!preview) return undefined;
    const ms = new Date(preview.expires_at).getTime() - Date.now();
    if (Number.isNaN(ms)) {
      // No usable expiry: do not keep a token we cannot time out.
      dropPreview();
      setError("The backend sent no valid expiry time for the consent token. Nothing was sent. Preview again.");
      return undefined;
    }
    const t = setTimeout(() => {
      dropPreview();
      setError("The consent token expired. Nothing was sent. Preview again.");
    }, Math.max(0, Math.min(ms, 2 ** 31 - 1)));
    return () => clearTimeout(t);
  }, [preview]);

  const edit = (k) => (e) => {
    setF({ ...f, [k]: e.target.value });
    dropPreview(); // any edit voids the preview
  };
  const setEv = (i, k, v) => {
    setEvidence(evidence.map((e, j) => (j === i ? { ...e, [k]: v } : e)));
    dropPreview();
  };

  async function doPreview(e) {
    e.preventDefault();
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError("");
    setResult(null);
    if (!f.claim.trim() || !f.summary.trim()) {
      inFlight.current = false;
      setBusy(false);
      setError("Claim and summary must not be empty.");
      return;
    }
    dropPreview();
    const version = draftVersion.current;
    try {
      const p = await previewConsent(buildDraft(f, evidence));
      if (version === draftVersion.current) setPreview(p);
      // else: the draft changed while waiting; the token is never shown or kept
    } catch (err) {
      if (version === draftVersion.current) setError(describeError(err, "preview"));
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  async function doSubmit() {
    // No send without a preview and an explicit tick.
    if (!preview || !agree || inFlight.current) return;
    inFlight.current = true;
    const { consent_token, payload } = preview;
    dropPreview(); // the token is single use: drop it before the call, whatever happens
    setBusy(true);
    setError("");
    try {
      const res = await submitReport(consent_token, payload);
      setResult(res);
      setF(EMPTY);
      setEvidence([]);
      if (onDone) onDone(res);
    } catch (err) {
      setError(describeError(err, "submit") + " The draft is kept; preview again to send.");
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  return (
    <section>
      <h2>New report</h2>
      <p className="note">
        Step 1: write a draft. Step 2: preview the redacted text. Step 3: agree and send. Nothing is stored before step 3.
        Do not paste whole chats or secrets.
      </p>
      <form onSubmit={doPreview}>
        {TEXT_FIELDS.map(([k, label, req]) =>
          k === "summary" ? (
            <label key={k}>{label}<textarea value={f[k]} onChange={edit(k)} required={req} rows={4} /></label>
          ) : (
            <label key={k}>{label}<input value={f[k]} onChange={edit(k)} required={req} /></label>
          ),
        )}
        <label>
          Who can see it
          <select value={f.visibility} onChange={edit("visibility")}>
            <option value="private">private (only you and moderators)</option>
            <option value="public">public (all signed-in users)</option>
          </select>
        </label>
        <label>
          AI verdict (your AI's guess, not proof)
          <select value={f.ai_verdict} onChange={edit("ai_verdict")}>
            {VERDICTS.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        </label>
        <label>
          AI confidence 0 to 1 (optional)
          <input type="number" min="0" max="1" step="0.01" value={f.ai_confidence} onChange={edit("ai_confidence")} />
        </label>
        <fieldset>
          <legend>Evidence (https links, up to 5)</legend>
          {evidence.map((ev, i) => (
            <div key={i}>
              <input aria-label={`Evidence URL ${i + 1}`} value={ev.url} onChange={(e) => setEv(i, "url", e.target.value)} />
              <select aria-label={`Evidence kind ${i + 1}`} value={ev.kind} onChange={(e) => setEv(i, "kind", e.target.value)}>
                {KINDS.map((k) => <option key={k}>{k}</option>)}
              </select>
              <input aria-label={`Evidence note ${i + 1}`} value={ev.note} maxLength={280} onChange={(e) => setEv(i, "note", e.target.value)} />
              <button type="button" onClick={() => { setEvidence(evidence.filter((_, j) => j !== i)); dropPreview(); }}>Remove</button>
            </div>
          ))}
          {evidence.length < 5 && (
            <button type="button" onClick={() => { setEvidence([...evidence, { url: "", kind: "docs", note: "" }]); dropPreview(); }}>
              Add evidence link
            </button>
          )}
        </fieldset>
        <button type="submit" disabled={busy}>Preview what would be sent</button>
      </form>

      {error && <p role="alert" className="warn">{error}</p>}

      {preview && (
        <div className="preview" data-testid="preview">
          <h3>Exactly what will be sent</h3>
          <p>
            Visibility: <strong>{preview.payload.visibility}</strong>
            {preview.payload.visibility === "private" ? " (only you and moderators can read it)" : " (all signed-in users can read it)"}
          </p>
          <p>
            Redactions: {preview.redactions.total}
            {Object.keys(preview.redactions.by_type).length > 0 &&
              ` (${Object.entries(preview.redactions.by_type).map(([k, v]) => `${k}: ${v}`).join(", ")})`}
          </p>
          <p className="note">Evidence links are not checked by Radar. Expires at {preview.expires_at}.</p>
          <pre className="plain" data-testid="payload">{JSON.stringify(preview.payload, null, 2)}</pre>
          <label className="inline">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            I have read this exact text and I agree to send it.
          </label>
          <button type="button" onClick={doSubmit} disabled={!agree || busy}>Submit report</button>
        </div>
      )}

      {result && (
        <div role="status" data-testid="result">
          <p>
            {result.duplicate
              ? "A matching report already exists. It was counted, no new report was made."
              : "Stored as an unverified community report. A moderator decides its status."}
          </p>
          <ReportBody report={result.report} />
        </div>
      )}
    </section>
  );
}
