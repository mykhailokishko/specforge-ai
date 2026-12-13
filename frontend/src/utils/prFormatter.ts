import type { AuditReport } from "../types/audit";

export function formatGitHubPRReview(report: AuditReport): string {
  const lines: string[] = [
    `## SpecForge AI Audit — ${report.status} (${report.compliance_score}/100)`,
    "",
    report.summary,
    "",
  ];

  if (report.violations.length === 0) {
    lines.push("No specification violations detected.");
  } else {
    lines.push("### Findings");
    for (const v of report.violations) {
      lines.push(`- **[${v.severity}] ${v.rule_violated}** (${v.line_hint || "general"})`);
      lines.push(`  - ${v.explanation}`);
      lines.push(`  - *Suggested fix:* ${v.suggested_fix}`);
    }
  }

  if (report.patch_diff) {
    lines.push("", "### Suggested Patch", "```diff", report.patch_diff, "```");
  }

  lines.push(
    "",
    `> Telemetry: \`${report.telemetry.model_used}\` · ${report.telemetry.tool_calls} tool calls · ${report.telemetry.latency_ms}ms`,
  );
  return lines.join("\n");
}
