import { Check, Copy, Download } from "lucide-react";
import { useState } from "react";
import type { AuditReport } from "../types/audit";
import { formatGitHubPRReview, formatPlainTextReport } from "../utils/prFormatter";

interface AuditReportCardProps {
  report: AuditReport;
}

type ExportFormat = "md" | "txt";

export function AuditReportCard({ report }: AuditReportCardProps) {
  const [copied, setCopied] = useState(false);
  const [exportFormat, setExportFormat] = useState<ExportFormat>("md");

  const getFormattedContent = (fmt: ExportFormat) =>
    fmt === "md" ? formatGitHubPRReview(report) : formatPlainTextReport(report);

  const handleCopyPR = async () => {
    await navigator.clipboard.writeText(getFormattedContent(exportFormat));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleDownload = () => {
    const content = getFormattedContent(exportFormat);
    const mime = exportFormat === "md" ? "text/markdown" : "text/plain";
    const blob = new Blob([content], { type: `${mime};charset=utf-8` });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `specforge-audit-${report.session_id.slice(0, 8) || "report"}.${exportFormat}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const statusBadge =
    report.status === "PASS"
      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
      : report.status === "WARN"
        ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
        : report.status === "NEEDS_CLARIFICATION"
          ? "bg-sky-500/20 text-sky-300 border-sky-500/40"
          : "bg-rose-500/20 text-rose-300 border-rose-500/40";

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className={`rounded-md border px-2.5 py-0.5 text-xs font-bold ${statusBadge}`}>
            {report.status}
          </span>
          <span className="text-sm font-semibold text-slate-100">
            Compliance Score: {report.compliance_score}/100
          </span>
          {report.not_in_spec && (
            <span className="rounded bg-amber-500/20 px-2 py-0.5 text-xs text-amber-300">
              Out of Spec
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Export format"
            value={exportFormat}
            onChange={(e) => setExportFormat(e.target.value as ExportFormat)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="md">.md (Markdown)</option>
            <option value="txt">.txt (Plain Text)</option>
          </select>

          <button
            type="button"
            onClick={() => void handleCopyPR()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "Copied" : "Copy"}
          </button>

          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-300 hover:bg-indigo-500/20"
          >
            <Download className="h-3.5 w-3.5" />
            Download .{exportFormat}
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-800/80 bg-slate-950/60">
        <table className="w-full text-left text-[11px] text-slate-300">
          <thead className="border-b border-slate-800 bg-slate-900/80 text-slate-400">
            <tr>
              <th className="px-3 py-1.5 font-medium">Format</th>
              <th className="px-3 py-1.5 font-medium">AI / RAG &amp; GitHub</th>
              <th className="px-3 py-1.5 font-medium">Human Reading</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            <tr className={exportFormat === "md" ? "bg-indigo-500/10" : ""}>
              <td className="px-3 py-1.5 font-mono font-semibold text-indigo-300">.md</td>
              <td className="px-3 py-1.5">Best for AI chunking, PR comments &amp; diff blocks</td>
              <td className="px-3 py-1.5">Rich headings &amp; syntax highlighting</td>
            </tr>
            <tr className={exportFormat === "txt" ? "bg-indigo-500/10" : ""}>
              <td className="px-3 py-1.5 font-mono font-semibold text-slate-200">.txt</td>
              <td className="px-3 py-1.5">No structure; minimal token overhead</td>
              <td className="px-3 py-1.5">Clean plain text for emails, Jira &amp; logs</td>
            </tr>
          </tbody>
        </table>
      </div>

      <p className="text-sm text-slate-300">{report.summary}</p>

      {report.clarifying_questions && report.clarifying_questions.length > 0 && (
        <div className="rounded-lg border border-sky-500/30 bg-sky-500/10 p-3">
          <div className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-sky-300">
            Clarifying Questions (to complete your specification)
          </div>
          <ul className="list-disc space-y-1 pl-4 text-xs text-slate-200">
            {report.clarifying_questions.map((q, idx) => (
              <li key={idx}>{q}</li>
            ))}
          </ul>
        </div>
      )}

      {report.violations.length > 0 && (
        <div className="flex flex-col gap-2">
          {report.violations.map((v, idx) => (
            <div key={idx} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-rose-300">
                  [{v.severity}] {v.rule_violated}
                </span>
                {v.line_hint && (
                  <span className="font-mono text-[11px] text-slate-500">{v.line_hint}</span>
                )}
              </div>
              <p className="text-xs text-slate-300">{v.explanation}</p>
              <p className="mt-1 text-xs text-emerald-300">Fix: {v.suggested_fix}</p>
            </div>
          ))}
        </div>
      )}

      {report.patch_diff && (
        <div>
          <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Suggested Patch Diff
          </div>
          <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-emerald-300">
            {report.patch_diff}
          </pre>
        </div>
      )}

      {report.generated_tests.length > 0 && (
        <div>
          <div className="mb-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Generated Pytest Regression Cases
          </div>
          <pre className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-indigo-200">
            {report.generated_tests.join("\n\n")}
          </pre>
        </div>
      )}
    </div>
  );
}
