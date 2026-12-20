import { describe, expect, it } from "vitest";
import type { AuditReport } from "../types/audit";
import { formatGitHubPRReview, formatPlainTextReport } from "./prFormatter";

describe("formatGitHubPRReview", () => {
  it("formats violations, patch diff, and telemetry into Markdown", () => {
    const report: AuditReport = {
      session_id: "s-1",
      status: "FAIL",
      compliance_score: 40,
      not_in_spec: false,
      summary: "Found 1 spec compliance issue(s).",
      violations: [
        {
          severity: "BLOCKER",
          rule_violated: "Payment Idempotency",
          explanation: "Missing row lock",
          suggested_fix: "Use SELECT FOR UPDATE",
          line_hint: "def pay",
        },
      ],
      generated_tests: [],
      patch_diff: "--- a/app.py\n+++ b/app.py",
      telemetry: {
        provider: "gemini",
        model_used: "gemini-2.5-flash",
        tool_calls: 3,
        tokens_used: 420,
        latency_ms: 850,
        rate_limit_wait_ms: 0,
        fallback_used: false,
        cache_hit: false,
        redactions: 0,
      },
    };

    const md = formatGitHubPRReview(report);
    expect(md).toContain("[BLOCKER] Payment Idempotency");
    expect(md).toContain("```diff");
    expect(md).toContain("gemini-2.5-flash");

    const txt = formatPlainTextReport(report);
    expect(txt).toContain("SPECFORGE AI AUDIT REPORT - FAIL");
    expect(txt).not.toContain("```diff");
  });

  it("renders clarifying questions for NEEDS_CLARIFICATION without saying no violations", () => {
    const report: AuditReport = {
      session_id: "s-2",
      status: "NEEDS_CLARIFICATION",
      compliance_score: 45,
      not_in_spec: false,
      summary: "Need more details.",
      violations: [],
      clarifying_questions: ["Which auth model?", "What pagination limit?"],
      generated_tests: [],
      patch_diff: "",
      telemetry: {
        provider: "mock",
        model_used: "deterministic-mock",
        tool_calls: 2,
        tokens_used: 200,
        latency_ms: 10,
        rate_limit_wait_ms: 0,
        fallback_used: false,
        cache_hit: false,
        redactions: 0,
      },
    };

    const md = formatGitHubPRReview(report);
    expect(md).toContain("### Clarifying Questions");
    expect(md).toContain("1. Which auth model?");
    expect(md).not.toContain("No specification violations detected.");

    const txt = formatPlainTextReport(report);
    expect(txt).toContain("CLARIFYING QUESTIONS:");
    expect(txt).toContain("1. Which auth model?");
    expect(txt).not.toContain("No specification violations detected.");
  });
});
