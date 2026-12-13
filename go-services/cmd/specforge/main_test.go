package main

import (
	"strings"
	"testing"

	"github.com/Inqvizi/specforge-ai/go-services/internal/client"
)

func TestShouldFailExit(t *testing.T) {
	repWarn := &client.AuditReport{Status: "WARN", ComplianceScore: 50}
	repFail := &client.AuditReport{
		Status:          "FAIL",
		ComplianceScore: 40,
		Violations:      []client.Violation{{Severity: "BLOCKER", RuleViolated: "IDOR"}},
	}

	if shouldFailExit(repWarn, "never", 0) {
		t.Fatal("expected never to not fail")
	}
	if !shouldFailExit(repWarn, "warn", 0) {
		t.Fatal("expected warn to fail on WARN")
	}
	if !shouldFailExit(repWarn, "never", 80) {
		t.Fatal("expected minScore 80 to fail when score is 50")
	}
	if !shouldFailExit(repFail, "blocker", 0) {
		t.Fatal("expected blocker to fail on BLOCKER violation")
	}
}

func TestFormatMarkdownReport(t *testing.T) {
	rep := &client.AuditReport{
		SessionID:       "sess-123",
		Status:          "FAIL",
		ComplianceScore: 40,
		Summary:         "Found issues",
		Violations: []client.Violation{
			{
				Severity:     "BLOCKER",
				RuleViolated: "Monetary Precision",
				Explanation:  "Used float",
				SuggestedFix: "Use Decimal",
			},
		},
		PatchDiff:      "--- a/app.py\n+++ b/app.py",
		GeneratedTests: []string{"def test_dec(): assert True"},
	}
	md := formatMarkdownReport(rep, "payment-idempotency-api")
	for _, want := range []string{"FAIL", "40/100", "Monetary Precision", "Use Decimal", "Patch Diff", "Generated Tests"} {
		if !strings.Contains(md, want) {
			t.Fatalf("expected markdown to contain %q", want)
		}
	}
}
