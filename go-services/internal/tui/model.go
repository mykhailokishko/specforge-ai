package tui

import (
	"context"
	"fmt"
	"os"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/charmbracelet/lipgloss"

	"github.com/mykhailokishko/specforge-ai/go-services/internal/client"
	"github.com/mykhailokishko/specforge-ai/go-services/internal/scrubber"
)

var (
	titleStyle  = lipgloss.NewStyle().Bold(true).Foreground(lipgloss.Color("63")).Padding(0, 1)
	panelStyle  = lipgloss.NewStyle().Border(lipgloss.RoundedBorder()).BorderForeground(lipgloss.Color("240")).Padding(0, 1)
	activeStyle = lipgloss.NewStyle().Foreground(lipgloss.Color("86")).Bold(true)
	errStyle    = lipgloss.NewStyle().Foreground(lipgloss.Color("196")).Bold(true)
	warnStyle   = lipgloss.NewStyle().Foreground(lipgloss.Color("214")).Bold(true)
	infoStyle   = lipgloss.NewStyle().Foreground(lipgloss.Color("39")).Bold(true)
	passStyle   = lipgloss.NewStyle().Foreground(lipgloss.Color("42")).Bold(true)
	mutedStyle  = lipgloss.NewStyle().Foreground(lipgloss.Color("244"))
)

type projectsLoadedMsg struct {
	projects []client.Project
	err      error
}

type auditFinishedMsg struct {
	report *client.AuditReport
	events []string
	err    error
}

type chatReplyMsg struct {
	reply string
	err   error
}

// Model represents the full-screen Bubble Tea TUI state.
type demoSnippet struct {
	label       string
	projectSlug string
	code        string
}

var demoSnippets = []demoSnippet{
	{
		label:       "Buggy Payment",
		projectSlug: "payment-idempotency-api",
		code:        "def process_payment(order_id: str, amount: float):\n    # Missing idempotency check & float used for money\n    return {\"status\": \"ok\"}",
	},
	{
		label:       "Compliant Payment",
		projectSlug: "payment-idempotency-api",
		code:        "from decimal import Decimal\ndef process_payment(idempotency_key: str, amount: Decimal):\n    if amount <= 0: raise ValueError('invalid')\n    # SELECT FOR UPDATE on idempotency_key\n    return {'status': 'charged'}",
	},
	{
		label:       "JWT & IDOR Flaw",
		projectSlug: "jwt-auth-middleware",
		code:        "def get_invoice(invoice_id: str, token: str, current_user):\n    claims = jwt.decode(token, SECRET, options={'verify_exp': False})\n    return db.query(Invoice).filter(Invoice.id == invoice_id).first()",
	},
	{
		label:       "Task Tracker",
		projectSlug: "task-tracker-api",
		code:        "def update_task(task_id: str, status: str):\n    return db.execute('SELECT * FROM tasks').fetchall()",
	},
}

type Model struct {
	api         *client.Client
	projects    []client.Project
	cursor      int
	demoIdx     int
	codeInput   string
	chatInput   string
	chatMode    bool
	showHelp    bool
	running     bool
	statusMsg   string
	traceEvents []string
	report      *client.AuditReport
	chatHistory []string
	width       int
	height      int
}

func NewModel(api *client.Client, initialFile string) Model {
	code := demoSnippets[0].code
	if initialFile != "" {
		if data, err := os.ReadFile(initialFile); err == nil {
			code = string(data)
		}
	}
	return Model{
		api:       api,
		codeInput: code,
		statusMsg: "Loading projects from Go Gateway...",
	}
}

func (m Model) Init() tea.Cmd {
	return func() tea.Msg {
		projects, err := m.api.ListProjects(context.Background())
		return projectsLoadedMsg{projects: projects, err: err}
	}
}

func (m Model) Update(msg tea.Msg) (tea.Model, tea.Cmd) {
	switch msg := msg.(type) {
	case tea.WindowSizeMsg:
		m.width = msg.Width
		m.height = msg.Height
	case projectsLoadedMsg:
		if msg.err != nil {
			m.statusMsg = fmt.Sprintf("Gateway error: %v", msg.err)
		} else {
			m.projects = msg.projects
			m.statusMsg = fmt.Sprintf("Loaded %d projects. [Enter] audit · [d] demo snippet · [c] chat · [?] help · [q] quit", len(m.projects))
		}
	case auditFinishedMsg:
		m.running = false
		if msg.err != nil {
			m.statusMsg = fmt.Sprintf("Audit failed: %v", msg.err)
		} else {
			m.report = msg.report
			m.traceEvents = msg.events
			m.statusMsg = fmt.Sprintf("Audit complete (%s · score %d/100). Press [c] to ask follow-up.", msg.report.Status, msg.report.ComplianceScore)
		}
	case chatReplyMsg:
		m.running = false
		if msg.err != nil {
			m.chatHistory = append(m.chatHistory, "Error: "+msg.err.Error())
		} else {
			m.chatHistory = append(m.chatHistory, "Agent: "+msg.reply)
		}
		m.statusMsg = "Reply received. Press [c] to ask another question."
	case tea.KeyMsg:
		if m.chatMode {
			switch msg.Type {
			case tea.KeyEsc:
				m.chatMode = false
			case tea.KeyEnter:
				q := strings.TrimSpace(m.chatInput)
				if q != "" && m.report != nil && m.report.SessionID != "" {
					m.chatHistory = append(m.chatHistory, "You: "+q)
					m.chatInput = ""
					m.chatMode = false
					m.running = true
					m.statusMsg = "Querying checkpoint memory..."
					sessID := m.report.SessionID
					return m, func() tea.Msg {
						reply, err := m.api.FollowUpChat(context.Background(), sessID, q)
						return chatReplyMsg{reply: reply, err: err}
					}
				}
			case tea.KeyBackspace:
				runes := []rune(m.chatInput)
				if len(runes) > 0 {
					m.chatInput = string(runes[:len(runes)-1])
				}
			case tea.KeySpace:
				m.chatInput += " "
			default:
				if msg.Type == tea.KeyRunes {
					m.chatInput += string(msg.Runes)
				}
			}
			return m, nil
		}

		switch msg.String() {
		case "q", "ctrl+c":
			return m, tea.Quit
		case "?", "h":
			m.showHelp = !m.showHelp
		case "d":
			m.demoIdx = (m.demoIdx + 1) % len(demoSnippets)
			snip := demoSnippets[m.demoIdx]
			m.codeInput = snip.code
			for i, p := range m.projects {
				if p.Slug == snip.projectSlug {
					m.cursor = i
					break
				}
			}
			m.statusMsg = fmt.Sprintf("Loaded demo snippet: %s (%s). Press [Enter] to audit.", snip.label, snip.projectSlug)
		case "up", "k":
			if m.cursor > 0 {
				m.cursor--
			}
		case "down", "j":
			if m.cursor < len(m.projects)-1 {
				m.cursor++
			}
		case "c":
			if m.report != nil && m.report.SessionID != "" {
				m.chatMode = true
				m.statusMsg = "Follow-up chat mode: type question and press [Enter] ([Esc] to cancel)"
			}
		case "enter":
			if !m.running && len(m.projects) > 0 {
				m.running = true
				m.traceEvents = nil
				proj := m.projects[m.cursor]
				scrubbed := scrubber.ScrubText(m.codeInput)
				m.statusMsg = fmt.Sprintf("Auditing against %s (local redactions: %d)...", proj.Slug, scrubbed.RedactionCount)
				return m, func() tea.Msg {
					var events []string
					rep, err := m.api.StreamAudit(context.Background(), proj.Slug, scrubbed.Text, func(ev client.SSEEvent) {
						events = append(events, fmt.Sprintf("%s: %s", ev.Event, ev.Raw))
					})
					return auditFinishedMsg{report: rep, events: events, err: err}
				}
			}
		}
	}
	return m, nil
}

func statusBadgeStyle(status string) lipgloss.Style {
	switch status {
	case "FAIL":
		return errStyle
	case "WARN":
		return warnStyle
	case "NEEDS_CLARIFICATION":
		return infoStyle
	default:
		return passStyle
	}
}

func (m Model) View() string {
	var b strings.Builder
	b.WriteString(titleStyle.Render("SpecForge AI — Go Bubble Tea Terminal Dashboard"))
	b.WriteString("\n")
	b.WriteString(mutedStyle.Render(m.statusMsg))
	b.WriteString("\n\n")

	var projLines []string
	for i, p := range m.projects {
		prefix := "  "
		if i == m.cursor {
			prefix = "> "
			projLines = append(projLines, activeStyle.Render(prefix+p.Name+" ("+p.Slug+")"))
		} else {
			projLines = append(projLines, prefix+p.Name+" ("+p.Slug+")")
		}
	}
	if len(projLines) == 0 {
		projLines = append(projLines, "(no projects loaded)")
	}
	b.WriteString(panelStyle.Render("Projects:\n" + strings.Join(projLines, "\n")))
	b.WriteString("\n\n")

	if m.report != nil {
		badge := statusBadgeStyle(m.report.Status).Render(m.report.Status)
		var repLines []string
		repLines = append(repLines, fmt.Sprintf("Status: %s | Score: %d/100 | OutOfSpec: %v | Model: %s | CacheHit: %v",
			badge, m.report.ComplianceScore, m.report.NotInSpec, m.report.Telemetry.ModelUsed, m.report.Telemetry.CacheHit))
		if m.report.Summary != "" {
			repLines = append(repLines, mutedStyle.Render(m.report.Summary))
		}
		if len(m.report.ClarifyingQuestions) > 0 {
			repLines = append(repLines, infoStyle.Render("Clarifying Questions:"))
			for i, q := range m.report.ClarifyingQuestions {
				repLines = append(repLines, fmt.Sprintf("  %d. %s", i+1, q))
			}
		}
		for _, v := range m.report.Violations {
			repLines = append(repLines, fmt.Sprintf("  [%s] %s — %s", v.Severity, v.RuleViolated, v.Explanation))
		}
		b.WriteString(panelStyle.Render(strings.Join(repLines, "\n")))
		b.WriteString("\n")
	}

	if len(m.chatHistory) > 0 {
		b.WriteString(panelStyle.Render("Follow-Up Checkpoint Chat:\n" + strings.Join(m.chatHistory, "\n")))
		b.WriteString("\n")
	}
	if m.chatMode {
		b.WriteString(activeStyle.Render("Ask > " + m.chatInput + "_"))
		b.WriteString("\n")
	}

	if m.showHelp {
		helpText := strings.Join([]string{
			"Shortcuts: [↑/↓] Select Spec · [Enter] Run Audit · [d] Cycle Demo Snippet · [c] Follow-Up Chat · [?] Toggle Help · [q] Quit",
			"One-Liners:",
			"  CLI Audit:  specforge audit --ci --project payment-idempotency-api --file evals/sample_buggy.py",
			"  PR Diff:    specforge audit --project payment-idempotency-api --diff-base main --json",
			"  PR Bot:     uv run python -m app.pr_bot --project payment-idempotency-api --base-ref main --fail-on-fail",
			"  MCP Server: uv run --directory backend python -m app.mcp_server",
			"Author: Mykhailo Kishko (https://github.com/mykhailokishko) · Repo: https://github.com/mykhailokishko/specforge-ai",
		}, "\n")
		b.WriteString("\n")
		b.WriteString(panelStyle.Render(mutedStyle.Render(helpText)))
		b.WriteString("\n")
	}

	return b.String()
}
