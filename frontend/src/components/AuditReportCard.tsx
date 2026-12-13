import { Check, Copy } from "lucide-react";
import { useState } from "react";
import type { AuditReport } from "../types/audit";
import { formatGitHubPRReview } from "../utils/prFormatter";

interface AuditReportCardProps {
  report: AuditReport;
}

export function AuditReportCard({ report }: AuditReportCardProps) {
  const [copied, setCopied] = useState(false);

  const handleCopyPR = async () => {
    await navigator.clipboard.writeText(formatGitHubPRReview(report));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const statusBadge =
    report.status === "PASS"
      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
      : report.status === "WARN"
        ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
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

        <button
          type="button"
          onClick={() => void handleCopyPR()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? "Copied PR Review" : "Copy as GitHub PR Review"}
        </button>
      </div>

      <p className="text-sm text-slate-300">{report.summary}</p>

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
