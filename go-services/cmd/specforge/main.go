package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"strings"
	"time"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/spf13/cobra"

	"github.com/mykhailokishko/specforge-ai/go-services/internal/client"
	"github.com/mykhailokishko/specforge-ai/go-services/internal/scrubber"
	"github.com/mykhailokishko/specforge-ai/go-services/internal/tui"
)

func getGatewayURL(flagVal string) string {
	if flagVal != "" {
		return flagVal
	}
	if env := os.Getenv("SPECFORGE_GATEWAY_URL"); env != "" {
		return env
	}
	return "http://localhost:8080"
}

func formatMarkdownReport(report *client.AuditReport, projectSlug string) string {
	var b strings.Builder
	fmt.Fprintf(&b, "## SpecForge AI Audit — `%s` (%d/100)\n\n", report.Status, report.ComplianceScore)
	fmt.Fprintf(&b, "- **Project:** `%s`\n- **Session:** `%s`\n- **Model:** `%s`\n- **OutOfSpec:** `%v`\n\n",
		projectSlug, report.SessionID, report.Telemetry.ModelUsed, report.NotInSpec)
	if report.Summary != "" {
		fmt.Fprintf(&b, "%s\n\n", report.Summary)
	}
	if len(report.ClarifyingQuestions) > 0 {
		b.WriteString("### Clarifying Questions\n\n")
		for i, q := range report.ClarifyingQuestions {
			fmt.Fprintf(&b, "%d. %s\n", i+1, q)
		}
		b.WriteString("\n")
	}
	if len(report.Violations) > 0 {
		b.WriteString("### Violations\n\n")
		for _, v := range report.Violations {
			fmt.Fprintf(&b, "- **[%s] %s**: %s\n  - *Fix:* %s\n", v.Severity, v.RuleViolated, v.Explanation, v.SuggestedFix)
		}
		b.WriteString("\n")
	}
	if strings.TrimSpace(report.PatchDiff) != "" {
		fmt.Fprintf(&b, "### Patch Diff\n\n```diff\n%s\n```\n\n", strings.TrimSpace(report.PatchDiff))
	}
	if len(report.GeneratedTests) > 0 {
		fmt.Fprintf(&b, "### Generated Tests\n\n```python\n%s\n```\n", strings.Join(report.GeneratedTests, "\n\n"))
	}
	return b.String()
}

func shouldFailExit(report *client.AuditReport, failOn string, minScore int) bool {
	if minScore > 0 && report.ComplianceScore < minScore {
		return true
	}
	switch strings.ToLower(failOn) {
	case "never", "":
		return false
	case "clarification":
		return report.Status == "NEEDS_CLARIFICATION" || report.Status == "WARN" || report.Status == "FAIL" || hasBlocker(report.Violations)
	case "warn":
		return report.Status == "WARN" || report.Status == "FAIL" || hasBlocker(report.Violations)
	case "fail":
		return report.Status == "FAIL"
	case "blocker":
		return report.Status == "FAIL" || hasBlocker(report.Violations)
	default:
		return report.Status == "FAIL" || hasBlocker(report.Violations)
	}
}

func main() {
	var gatewayURL string
	var timeoutSec int

	rootCmd := &cobra.Command{
		Use:   "specforge",
		Short: "SpecForge AI terminal CLI & Bubble Tea TUI",
		Long: "SpecForge AI — Spec-Driven Development Compliance Auditor.\n" +
			"Author: Mykhailo Kishko (https://github.com/mykhailokishko)\n" +
			"Repo:   https://github.com/mykhailokishko/specforge-ai",
		Example: strings.Join([]string{
			"  specforge audit -p payment-idempotency-api -c \"def pay(amount: float): pass\" --ci",
			"  specforge audit -p payment-idempotency-api --spec-file ./spec.md -f ./app.py --format md -o report.md",
			"  cat app.py | specforge audit -p jwt-auth-middleware --stdin --json --min-score 80",
			"  specforge audit -p payment-idempotency-api --diff-base main --ask \"How to fix BLOCKER?\"",
			"  specforge projects --json",
			"  specforge session <session-id> --json",
			"  specforge chat <session-id> -m \"Show me a Decimal example\"",
			"  specforge tui",
		}, "\n"),
	}
	rootCmd.PersistentFlags().StringVarP(&gatewayURL, "gateway", "g", "", "Go Gateway URL (env: SPECFORGE_GATEWAY_URL, default: http://localhost:8080)")
	rootCmd.PersistentFlags().IntVar(&timeoutSec, "timeout", 60, "HTTP/SSE request timeout in seconds")

	newClient := func() *client.Client {
		c := client.New(getGatewayURL(gatewayURL))
		if timeoutSec > 0 {
			c.HTTPClient.Timeout = time.Duration(timeoutSec) * time.Second
		}
		return c
	}

	var tuiFile string
	tuiCmd := &cobra.Command{
		Use:   "tui",
		Short: "Launch interactive Bubble Tea terminal dashboard",
		RunE: func(cmd *cobra.Command, args []string) error {
			p := tea.NewProgram(tui.NewModel(newClient(), tuiFile), tea.WithAltScreen())
			_, err := p.Run()
			return err
		},
	}
	tuiCmd.Flags().StringVarP(&tuiFile, "file", "f", "", "Optional local file to load into audit buffer")

	var projectSlug string
	var auditFile string
	var inlineCode string
	var useStdin bool
	var staged bool
	var diffBase string
	var specFile string
	var ciMode bool
	var jsonOut bool
	var formatOut string
	var outputPath string
	var quiet bool
	var noScrub bool
	var failOn string
	var minScore int
	var askFollowUp string

	auditCmd := &cobra.Command{
		Use:   "audit",
		Short: "Run 1-line spec-driven code audit with configurable flags",
		RunE: func(cmd *cobra.Command, args []string) error {
			var rawCode string
			switch {
			case inlineCode != "":
				rawCode = inlineCode
			case useStdin:
				b, err := io.ReadAll(os.Stdin)
				if err != nil {
					return fmt.Errorf("failed reading stdin: %w", err)
				}
				rawCode = string(b)
			case staged:
				out, err := exec.Command("git", "diff", "--cached").Output()
				if err != nil {
					return fmt.Errorf("git diff --cached failed: %w", err)
				}
				rawCode = string(out)
			case diffBase != "":
				out, err := exec.Command("git", "diff", diffBase+"...HEAD").Output()
				if err != nil {
					return fmt.Errorf("git diff %s...HEAD failed: %w", diffBase, err)
				}
				rawCode = string(out)
			case auditFile != "":
				b, err := os.ReadFile(auditFile)
				if err != nil {
					return err
				}
				rawCode = string(b)
			default:
				return fmt.Errorf("provide --code, --file, --stdin, --staged, or --diff-base")
			}

			if strings.TrimSpace(rawCode) == "" {
				fmt.Println("SpecForge Audit: empty input, nothing to audit.")
				return nil
			}

			api := newClient()
			if specFile != "" {
				specBytes, err := os.ReadFile(specFile)
				if err != nil {
					return fmt.Errorf("failed reading --spec-file: %w", err)
				}
				if err := api.IndexSpec(context.Background(), projectSlug, projectSlug, string(specBytes)); err != nil {
					return fmt.Errorf("failed indexing --spec-file: %w", err)
				}
			}

			payloadText := rawCode
			if !noScrub {
				scrubbed := scrubber.ScrubText(rawCode)
				payloadText = scrubbed.Text
				if scrubbed.RedactionCount > 0 && !quiet && !jsonOut {
					fmt.Fprintf(os.Stderr, "[scrubber] Redacted %d secret(s) locally before transmission (%s)\n",
						scrubbed.RedactionCount, strings.Join(scrubbed.MatchedRules, ", "))
				}
			}

			resolvedFormat := strings.ToLower(formatOut)
			if jsonOut {
				resolvedFormat = "json"
			}

			report, err := api.StreamAudit(context.Background(), projectSlug, payloadText, func(ev client.SSEEvent) {
				if quiet || resolvedFormat == "json" || resolvedFormat == "md" || resolvedFormat == "markdown" {
					return
				}
				if !ciMode || ev.Event == "node_started" || ev.Event == "rate_limit_wait" {
					fmt.Printf("[sse] %s: %s\n", ev.Event, ev.Raw)
				}
			})
			if err != nil {
				return err
			}

			var rendered string
			switch resolvedFormat {
			case "json":
				b, err := json.MarshalIndent(report, "", "  ")
				if err != nil {
					return err
				}
				rendered = string(b) + "\n"
			case "md", "markdown":
				rendered = formatMarkdownReport(report, projectSlug)
			default:
				var sb strings.Builder
				fmt.Fprintf(&sb, "\n=== SpecForge Audit Report ===\nSession: %s | Status: %s | Score: %d/100 | OutOfSpec: %v | Model: %s | CacheHit: %v | Fallback: %v\n",
					report.SessionID, report.Status, report.ComplianceScore, report.NotInSpec, report.Telemetry.ModelUsed, report.Telemetry.CacheHit, report.Telemetry.FallbackUsed)
				for _, v := range report.Violations {
					fmt.Fprintf(&sb, "- [%s] %s: %s\n  Fix: %s\n", v.Severity, v.RuleViolated, v.Explanation, v.SuggestedFix)
				}
				if len(report.ClarifyingQuestions) > 0 {
					sb.WriteString("\nClarifying Questions:\n")
					for i, q := range report.ClarifyingQuestions {
						fmt.Fprintf(&sb, "  %d. %s\n", i+1, q)
					}
				}
				rendered = sb.String()
			}

			if outputPath != "" {
				if err := os.WriteFile(outputPath, []byte(rendered), 0o600); err != nil {
					return fmt.Errorf("failed writing --output: %w", err)
				}
			}
			fmt.Print(rendered)

			if askFollowUp != "" && report.SessionID != "" {
				qText := askFollowUp
				if !noScrub {
					qText = scrubber.ScrubText(askFollowUp).Text
				}
				reply, err := api.FollowUpChat(context.Background(), report.SessionID, qText)
				if err != nil {
					return fmt.Errorf("follow-up chat failed: %w", err)
				}
				fmt.Printf("\n=== Follow-Up Reply ===\n%s\n", reply)
			}

			effectiveFailOn := failOn
			if ciMode && effectiveFailOn == "never" {
				effectiveFailOn = "blocker"
			}
			if shouldFailExit(report, effectiveFailOn, minScore) {
				os.Exit(1)
			}
			return nil
		},
	}
	auditCmd.Flags().StringVarP(&projectSlug, "project", "p", "payment-idempotency-api", "Target project slug")
	auditCmd.Flags().StringVarP(&auditFile, "file", "f", "", "File to audit")
	auditCmd.Flags().StringVarP(&inlineCode, "code", "c", "", "Inline code snippet or task description")
	auditCmd.Flags().BoolVar(&useStdin, "stdin", false, "Read code/diff from stdin")
	auditCmd.Flags().BoolVar(&staged, "staged", false, "Audit staged git diff")
	auditCmd.Flags().StringVar(&diffBase, "diff-base", "", "Audit git diff against base ref (e.g. main)")
	auditCmd.Flags().StringVar(&specFile, "spec-file", "", "Index a Markdown spec file before auditing")
	auditCmd.Flags().BoolVar(&ciMode, "ci", false, "CI mode: exit 1 on FAIL/BLOCKER")
	auditCmd.Flags().BoolVar(&jsonOut, "json", false, "Shorthand for --format json")
	auditCmd.Flags().StringVar(&formatOut, "format", "text", "Output format: text | json | markdown")
	auditCmd.Flags().StringVarP(&outputPath, "output", "o", "", "Write rendered report to file")
	auditCmd.Flags().BoolVarP(&quiet, "quiet", "q", false, "Suppress live SSE progress frames")
	auditCmd.Flags().BoolVar(&noScrub, "no-scrub", false, "Disable client-side secret scrubbing")
	auditCmd.Flags().StringVar(&failOn, "fail-on", "never", "Exit 1 condition: never | blocker | fail | warn | clarification")
	auditCmd.Flags().IntVar(&minScore, "min-score", 0, "Exit 1 if compliance_score < min-score (1..100)")
	auditCmd.Flags().StringVarP(&askFollowUp, "ask", "a", "", "Immediately ask a follow-up question after audit")

	var indexProject string
	var indexName string
	indexCmd := &cobra.Command{
		Use:   "index <spec.md>",
		Short: "Upload and index a Markdown specification",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			b, err := os.ReadFile(args[0])
			if err != nil {
				return err
			}
			if indexName == "" {
				indexName = indexProject
			}
			if err := newClient().IndexSpec(context.Background(), indexProject, indexName, string(b)); err != nil {
				return err
			}
			fmt.Printf("Indexed %s into project %s\n", args[0], indexProject)
			return nil
		},
	}
	indexCmd.Flags().StringVarP(&indexProject, "project", "p", "custom-spec", "Project slug")
	indexCmd.Flags().StringVarP(&indexName, "name", "n", "", "Project display name")

	var projectsJSON bool
	projectsCmd := &cobra.Command{
		Use:   "projects",
		Short: "List all indexed specification projects",
		RunE: func(cmd *cobra.Command, args []string) error {
			items, err := newClient().ListProjects(context.Background())
			if err != nil {
				return err
			}
			if projectsJSON {
				enc := json.NewEncoder(os.Stdout)
				enc.SetIndent("", "  ")
				return enc.Encode(items)
			}
			for _, p := range items {
				fmt.Printf("- %s (%s, %d rules)\n", p.Slug, p.Name, p.ChunkCount)
			}
			return nil
		},
	}
	projectsCmd.Flags().BoolVar(&projectsJSON, "json", false, "Emit projects as JSON")

	var sessionJSON bool
	sessionCmd := &cobra.Command{
		Use:   "session <session-id>",
		Short: "Restore and display an audit session with trace and chat history",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			detail, err := newClient().GetSession(context.Background(), args[0])
			if err != nil {
				return err
			}
			if sessionJSON {
				enc := json.NewEncoder(os.Stdout)
				enc.SetIndent("", "  ")
				return enc.Encode(detail)
			}
			fmt.Printf("Session: %s | Project: %s\n", detail.SessionID, detail.ProjectSlug)
			if len(detail.VisitedNodes) > 0 {
				fmt.Printf("Graph:   %s\n", strings.Join(detail.VisitedNodes, " -> "))
			}
			if detail.FinalReport != nil {
				fmt.Printf("Report:  %s (%d/100) — %s\n",
					detail.FinalReport.Status, detail.FinalReport.ComplianceScore, detail.FinalReport.Summary)
			}
			if len(detail.TraceSpans) > 0 {
				fmt.Println("\nTrace Spans:")
				for _, sp := range detail.TraceSpans {
					fmt.Printf("  - %s (%dms): %s\n", sp.Node, sp.LatencyMs, sp.Detail)
				}
			}
			if len(detail.ChatHistory) > 0 {
				fmt.Println("\nChat History:")
				for _, turn := range detail.ChatHistory {
					fmt.Printf("  [%s] %s\n", turn.Role, turn.Content)
				}
			}
			return nil
		},
	}
	sessionCmd.Flags().BoolVar(&sessionJSON, "json", false, "Emit session detail as JSON")

	var chatMessage string
	var chatNoScrub bool
	chatCmd := &cobra.Command{
		Use:   "chat <session-id>",
		Short: "Ask a follow-up question on an existing audit session",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			if strings.TrimSpace(chatMessage) == "" {
				return fmt.Errorf("provide --message <question>")
			}
			payload := chatMessage
			if !chatNoScrub {
				payload = scrubber.ScrubText(chatMessage).Text
			}
			reply, err := newClient().FollowUpChat(context.Background(), args[0], payload)
			if err != nil {
				return err
			}
			fmt.Println(reply)
			return nil
		},
	}
	chatCmd.Flags().StringVarP(&chatMessage, "message", "m", "", "Follow-up question")
	chatCmd.Flags().BoolVar(&chatNoScrub, "no-scrub", false, "Disable client-side secret scrubbing")

	var doctorJSON bool
	doctorCmd := &cobra.Command{
		Use:   "doctor",
		Short: "Check Go Gateway & Python Backend connectivity",
		RunE: func(cmd *cobra.Command, args []string) error {
			res, err := newClient().Health(context.Background())
			if err != nil {
				return err
			}
			if doctorJSON {
				enc := json.NewEncoder(os.Stdout)
				enc.SetIndent("", "  ")
				return enc.Encode(res)
			}
			fmt.Printf("SpecForge Doctor OK: %v\n", res)
			return nil
		},
	}
	doctorCmd.Flags().BoolVar(&doctorJSON, "json", false, "Emit health status as JSON")

	rootCmd.AddCommand(tuiCmd, auditCmd, indexCmd, projectsCmd, sessionCmd, chatCmd, doctorCmd)
	if err := rootCmd.Execute(); err != nil {
		os.Exit(1)
	}
}

func hasBlocker(vs []client.Violation) bool {
	for _, v := range vs {
		if strings.EqualFold(v.Severity, "BLOCKER") {
			return true
		}
	}
	return false
}
