import { useEffect, useState } from "react";
import { getReport, withdrawReport, describeError } from "../api.js";
import { ReportBody } from "./Report.jsx";

export default function ReportDetail({ id }) {
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  useEffect(() => {
    let live = true;
    setReport(null);
    setError("");
    getReport(id)
      .then((r) => live && setReport(r))
      .catch((e) => live && setError(describeError(e, "detail")));
    return () => {
      live = false;
    };
  }, [id]);

  async function withdraw() {
    if (!window.confirm("Withdraw this report? Its text is overwritten. Old copies may remain in backups.")) return;
    try {
      setReport(await withdrawReport(id));
      setNote("Withdrawn.");
    } catch (e) {
      setError(describeError(e, "detail"));
    }
  }

  return (
    <section>
      <h2>Report</h2>
      {error && <p role="alert" className="warn">{error}</p>}
      {note && <p role="status">{note}</p>}
      {report && <ReportBody report={report} />}
      {report && report.is_mine && !report.withdrawn_at && <button onClick={withdraw}>Withdraw my report</button>}
    </section>
  );
}
