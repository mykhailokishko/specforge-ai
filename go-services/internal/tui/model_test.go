package tui

import (
	"strings"
	"testing"

	tea "github.com/charmbracelet/bubbletea"

	"github.com/mykhailokishko/specforge-ai/go-services/internal/client"
)

func TestChatModeAllowsSpacesAndUTF8Backspace(t *testing.T) {
	m := NewModel(client.New("http://localhost:8080"), "")
	m.chatMode = true

	for _, k := range []tea.KeyMsg{
		{Type: tea.KeyRunes, Runes: []rune("h")},
		{Type: tea.KeyRunes, Runes: []rune("i")},
		{Type: tea.KeySpace},
		{Type: tea.KeyRunes, Runes: []rune("т")},
		{Type: tea.KeyRunes, Runes: []rune("у")},
		{Type: tea.KeyBackspace},
	} {
		next, _ := m.Update(k)
		m = next.(Model)
	}
	if m.chatInput != "hi т" {
		t.Fatalf("expected 'hi т', got %q", m.chatInput)
	}
}

func TestHelpToggleAndDemoCycle(t *testing.T) {
	m := NewModel(client.New("http://localhost:8080"), "")
	m.projects = []client.Project{
		{Slug: "jwt-auth-middleware", Name: "JWT Auth"},
		{Slug: "payment-idempotency-api", Name: "Payment API"},
	}

	next, _ := m.Update(tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune("?")})
	m = next.(Model)
	if !m.showHelp || !strings.Contains(m.View(), "Mykhailo Kishko") {
		t.Fatalf("expected help panel with author info")
	}

	next, _ = m.Update(tea.KeyMsg{Type: tea.KeyRunes, Runes: []rune("d")})
	m = next.(Model)
	if m.demoIdx != 1 || m.cursor != 1 {
		t.Fatalf("expected demoIdx=1 and cursor=1, got demoIdx=%d cursor=%d", m.demoIdx, m.cursor)
	}
}

func TestNeedsClarificationRendersQuestionsAndNonPassBadge(t *testing.T) {
	m := NewModel(client.New("http://localhost:8080"), "")
	m.report = &client.AuditReport{
		SessionID:       "sess-clarify-001",
		Status:          "NEEDS_CLARIFICATION",
		ComplianceScore: 45,
		NotInSpec:       false,
		Summary:         "Feature description omits authentication and pagination details.",
		Violations:      []client.Violation{},
		ClarifyingQuestions: []string{
			"Which authentication model should protect these endpoints?",
			"What maximum page size and default pagination limit apply?",
		},
		GeneratedTests: []string{},
		PatchDiff:      "",
		Telemetry: client.Telemetry{
			Provider:   "mock",
			ModelUsed:  "deterministic-mock",
			ToolCalls:  2,
			TokensUsed: 240,
			LatencyMs:  12,
			CacheHit:   false,
		},
	}
	view := m.View()
	for _, want := range []string{
		"NEEDS_CLARIFICATION",
		"Score: 45/100",
		"OutOfSpec: false",
		"Model: deterministic-mock",
		"Feature description omits authentication and pagination details.",
		"Clarifying Questions:",
		"1. Which authentication model should protect these endpoints?",
		"2. What maximum page size and default pagination limit apply?",
	} {
		if !strings.Contains(view, want) {
			t.Fatalf("expected view to contain %q, got:\n%s", want, view)
		}
	}
	if statusBadgeStyle("NEEDS_CLARIFICATION").GetForeground() == passStyle.GetForeground() {
		t.Fatalf("expected NEEDS_CLARIFICATION not to use passStyle foreground")
	}
	if statusBadgeStyle("NEEDS_CLARIFICATION").GetForeground() != infoStyle.GetForeground() {
		t.Fatalf("expected NEEDS_CLARIFICATION to use infoStyle foreground")
	}
}
