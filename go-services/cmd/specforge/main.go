package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"strings"

	tea "github.com/charmbracelet/bubbletea"
	"github.com/spf13/cobra"

	"github.com/Inqvizi/specforge-ai/go-services/internal/client"
	"github.com/Inqvizi/specforge-ai/go-services/internal/scrubber"
	"github.com/Inqvizi/specforge-ai/go-services/internal/tui"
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

func main() {
	var gatewayURL string

	rootCmd := &cobra.Command{
		Use:   "specforge",
		Short: "SpecForge AI terminal CLI & Bubble Tea TUI",
		Long: "SpecForge AI — Spec-Driven Development Compliance Auditor.\n" +
			"Author: Mykhailo Kishko (https://github.com/mykhailokishko)\n" +
			"Repo:   https://github.com/mykhailokishko/specforge-ai",
		Example: strings.Join([]string{
			"  specforge doctor",
			"  specforge projects",
			"  specforge tui",
			"  specforge audit --ci --project payment-idempotency-api --file evals/sample_buggy.py",
			"  specforge audit --project payment-idempotency-api --diff-base main --json",
			"  specforge audit --staged --project jwt-auth-middleware",
			"  specforge index ./my_spec.md --project my-api --name \"My API\"",
			"  specforge chat <session-id> --message \"How do I fix the BLOCKER?\"",
		}, "\n"),
	}
	rootCmd.PersistentFlags().StringVar(&gatewayURL, "gateway", "", "Go Gateway URL (default http://localhost:8080)")

	var tuiFile string
	tuiCmd := &cobra.Command{
		Use:   "tui",
		Short: "Launch interactive Bubble Tea terminal dashboard",
		RunE: func(cmd *cobra.Command, args []string) error {
			api := client.New(getGatewayURL(gatewayURL))
			p := tea.NewProgram(tui.NewModel(api, tuiFile), tea.WithAltScreen())
			_, err := p.Run()
			return err
		},
	}
	tuiCmd.Flags().StringVar(&tuiFile, "file", "", "Optional local file to load into audit buffer")

	var projectSlug string
	var auditFile string
	var staged bool
	var diffBase string
	var ciMode bool
	var jsonOut bool
	auditCmd := &cobra.Command{
		Use:   "audit",
		Short: "Run spec-driven code audit with client-side secret scrubbing",
		RunE: func(cmd *cobra.Command, args []string) error {
			var rawCode string
			if staged {
				out, err := exec.Command("git", "diff", "--cached").Output()
				if err != nil {
					return fmt.Errorf("git diff --cached failed: %w", err)
				}
				rawCode = string(out)
			} else if diffBase != "" {
				out, err := exec.Command("git", "diff", diffBase+"...HEAD").Output()
				if err != nil {
					return fmt.Errorf("git diff %s...HEAD failed: %w", diffBase, err)
				}
				rawCode = string(out)
			} else if auditFile != "" {
				b, err := os.ReadFile(auditFile)
				if err != nil {
					return err
				}
				rawCode = string(b)
			} else {
				return fmt.Errorf("provide --file <path>, --staged, or --diff-base <ref>")
			}

			if strings.TrimSpace(rawCode) == "" {
				fmt.Println("SpecForge Audit: empty diff/input, nothing to audit.")
				return nil
			}

			scrubbed := scrubber.ScrubText(rawCode)
			if scrubbed.RedactionCount > 0 {
				fmt.Fprintf(os.Stderr, "[scrubber] Redacted %d secret(s) locally before transmission (%s)\n",
					scrubbed.RedactionCount, strings.Join(scrubbed.MatchedRules, ", "))
			}

			api := client.New(getGatewayURL(gatewayURL))
			report, err := api.StreamAudit(context.Background(), projectSlug, scrubbed.Text, func(ev client.SSEEvent) {
				if jsonOut {
					return
				}
				if !ciMode || ev.Event == "node_started" || ev.Event == "rate_limit_wait" {
					fmt.Printf("[sse] %s: %s\n", ev.Event, ev.Raw)
				}
			})
			if err != nil {
				return err
			}

			if jsonOut {
				enc := json.NewEncoder(os.Stdout)
				enc.SetIndent("", "  ")
				if err := enc.Encode(report); err != nil {
					return err
				}
			} else {
				fmt.Printf("\n=== SpecForge Audit Report ===\nSession: %s | Status: %s | Score: %d/100 | OutOfSpec: %v | Model: %s | CacheHit: %v | Fallback: %v\n",
					report.SessionID, report.Status, report.ComplianceScore, report.NotInSpec, report.Telemetry.ModelUsed, report.Telemetry.CacheHit, report.Telemetry.FallbackUsed)
				for _, v := range report.Violations {
					fmt.Printf("- [%s] %s: %s\n  Fix: %s\n", v.Severity, v.RuleViolated, v.Explanation, v.SuggestedFix)
				}
			}

			if ciMode && (report.Status == "FAIL" || hasBlocker(report.Violations)) {
				os.Exit(1)
			}
			return nil
		},
	}
	auditCmd.Flags().StringVar(&projectSlug, "project", "payment-idempotency-api", "Target project slug")
	auditCmd.Flags().StringVar(&auditFile, "file", "", "File to audit")
	auditCmd.Flags().BoolVar(&staged, "staged", false, "Audit staged git diff")
	auditCmd.Flags().StringVar(&diffBase, "diff-base", "", "Audit git diff against base ref (e.g. main)")
	auditCmd.Flags().BoolVar(&ciMode, "ci", false, "Exit with code 1 on FAIL/BLOCKER")
	auditCmd.Flags().BoolVar(&jsonOut, "json", false, "Emit final AuditReport as JSON")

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
			api := client.New(getGatewayURL(gatewayURL))
			if err := api.IndexSpec(context.Background(), indexProject, indexName, string(b)); err != nil {
				return err
			}
			fmt.Printf("Indexed %s into project %s\n", args[0], indexProject)
			return nil
		},
	}
	indexCmd.Flags().StringVar(&indexProject, "project", "custom-spec", "Project slug")
	indexCmd.Flags().StringVar(&indexName, "name", "", "Project display name")

	doctorCmd := &cobra.Command{
		Use:   "doctor",
		Short: "Check Go Gateway & Python Backend connectivity",
		RunE: func(cmd *cobra.Command, args []string) error {
			api := client.New(getGatewayURL(gatewayURL))
			res, err := api.Health(context.Background())
			if err != nil {
				return err
			}
			fmt.Printf("SpecForge Doctor OK: %v\n", res)
			return nil
		},
	}

	projectsCmd := &cobra.Command{
		Use:   "projects",
		Short: "List all indexed specification projects",
		RunE: func(cmd *cobra.Command, args []string) error {
			api := client.New(getGatewayURL(gatewayURL))
			items, err := api.ListProjects(context.Background())
			if err != nil {
				return err
			}
			for _, p := range items {
				fmt.Printf("- %s (%s, %d rules)\n", p.Slug, p.Name, p.ChunkCount)
			}
			return nil
		},
	}

	var chatMessage string
	chatCmd := &cobra.Command{
		Use:   "chat <session-id>",
		Short: "Ask a follow-up question on an existing audit session",
		Args:  cobra.ExactArgs(1),
		RunE: func(cmd *cobra.Command, args []string) error {
			if strings.TrimSpace(chatMessage) == "" {
				return fmt.Errorf("provide --message <question>")
			}
			scrubbed := scrubber.ScrubText(chatMessage)
			api := client.New(getGatewayURL(gatewayURL))
			reply, err := api.FollowUpChat(context.Background(), args[0], scrubbed.Text)
			if err != nil {
				return err
			}
			fmt.Println(reply)
			return nil
		},
	}
	chatCmd.Flags().StringVar(&chatMessage, "message", "", "Follow-up question")

	rootCmd.AddCommand(tuiCmd, auditCmd, indexCmd, projectsCmd, chatCmd, doctorCmd)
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
