// Report display. All community text is rendered as plain React text nodes.
export function safeHttps(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" ? u.toString() : null;
  } catch {
    return null;
  }
}

export function ModerationBlock({ report }) {
  return (
    <div className="block moderation" data-testid="moderation-block">
      <strong>Moderator check</strong>
      <div>
        Status: <span className={`badge m-${report.moderation_status}`}>{report.moderation_status}</span>
      </div>
      <div>Human verified: {report.human_verified ? "yes" : "no"}</div>
      {report.moderation_status === "PENDING" && <div className="note">Not checked by a moderator yet.</div>}
    </div>
  );
}

export function AiBlock({ report }) {
  const c = report.ai_confidence;
  return (
    <div className="block ai" data-testid="ai-block">
      <strong>AI estimate, not proof</strong>
      <div>
        Verdict from the submitter's AI: <span className="badge">{report.ai_verdict}</span>
      </div>
      <div>
        Confidence: {c === null || c === undefined ? "none given" : c.toFixed(2)} ({report.ai_confidence_label})
      </div>
    </div>
  );
}

export function Evidence({ items }) {
  if (!items || items.length === 0) return <p className="note">No evidence links.</p>;
  return (
    <ul className="evidence">
      {items.map((e, i) => {
        const href = safeHttps(e.url);
        return (
          <li key={i}>
            [{e.kind}]{" "}
            {href ? (
              <a href={href} target="_blank" rel="noopener noreferrer">
                {new URL(href).hostname}
              </a>
            ) : (
              <span>{e.url} (not a safe https link)</span>
            )}
            {e.note ? <span> - {e.note}</span> : null}
          </li>
        );
      })}
      <li className="note">Evidence links are submitted by users and are not checked by Radar.</li>
    </ul>
  );
}

export function ReportCard({ report, onOpen }) {
  return (
    <article className="card">
      <h3>
        <button className="link" onClick={() => onOpen(report.id)}>
          {report.claim}
        </button>
      </h3>
      <p className="meta">
        {[report.library, report.library_version, report.language].filter(Boolean).join(" ") || "no library given"}
        {" | "}
        {report.visibility}
        {report.is_mine ? " | yours" : ""}
      </p>
      <div className="pair">
        <ModerationBlock report={report} />
        <AiBlock report={report} />
      </div>
    </article>
  );
}

export function ReportBody({ report }) {
  const rows = [
    ["Claim", report.claim],
    ["Wrong fact", report.wrong_fact],
    ["Correct fact", report.correct_fact],
    ["Summary", report.summary],
    ["Library", report.library],
    ["Version", report.library_version],
    ["Language", report.language],
    ["Tool", report.tool_name],
    ["Model", report.model_name],
  ];
  return (
    <div>
      <dl>
        {rows
          .filter(([, v]) => v)
          .map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd className="plain">{v}</dd>
            </div>
          ))}
      </dl>
      <div className="pair">
        <ModerationBlock report={report} />
        <AiBlock report={report} />
      </div>
      <p className="meta">
        Visibility: {report.visibility} | Reported again by others: {report.duplicate_count} | Redactions:{" "}
        {report.redaction_count} | Created: {report.created_at}
      </p>
      <Evidence items={report.evidence} />
    </div>
  );
}
