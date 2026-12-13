package tui

import (
	"strings"
	"testing"

	tea "github.com/charmbracelet/bubbletea"

	"github.com/Inqvizi/specforge-ai/go-services/internal/client"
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
