import type { AuditReport } from "../types/audit";

export function formatGitHubPRReview(report: AuditReport): string {
  const lines: string[] = [
    `## SpecForge AI Audit — ${report.status} (${report.compliance_score}/100)`,
    "",
    report.summary,
    "",
  ];

  if (report.clarifying_questions && report.clarifying_questions.length > 0) {
    lines.push("### Clarifying Questions");
    report.clarifying_questions.forEach((q, idx) => {
      lines.push(`${idx + 1}. ${q}`);
    });
    lines.push("");
  }

  if (report.violations.length === 0 && report.status !== "NEEDS_CLARIFICATION") {
    lines.push("No specification violations detected.");
  } else if (report.violations.length > 0) {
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

export function formatPlainTextReport(report: AuditReport): string {
  const lines: string[] = [
    `SPECFORGE AI AUDIT REPORT - ${report.status} (${report.compliance_score}/100)`,
    "=".repeat(60),
    report.summary,
    "",
  ];

  if (report.clarifying_questions && report.clarifying_questions.length > 0) {
    lines.push("CLARIFYING QUESTIONS:");
    report.clarifying_questions.forEach((q, idx) => {
      lines.push(`  ${idx + 1}. ${q}`);
    });
    lines.push("");
  }

  if (report.violations.length === 0 && report.status !== "NEEDS_CLARIFICATION") {
    lines.push("No specification violations detected.");
  } else if (report.violations.length > 0) {
    lines.push("FINDINGS:");
    for (const v of report.violations) {
      lines.push(`* [${v.severity}] ${v.rule_violated} (${v.line_hint || "general"})`);
      lines.push(`  Reason: ${v.explanation}`);
      lines.push(`  Fix:    ${v.suggested_fix}`);
    }
  }

  if (report.patch_diff) {
    lines.push("", "SUGGESTED PATCH:", report.patch_diff);
  }

  lines.push(
    "",
    `Telemetry: ${report.telemetry.model_used} | ${report.telemetry.tool_calls} tool calls | ${report.telemetry.latency_ms}ms`,
  );
  return lines.join("\n");
}
