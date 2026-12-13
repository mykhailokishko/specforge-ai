package main

import (
	"context"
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
	var ciMode bool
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
			} else if auditFile != "" {
				b, err := os.ReadFile(auditFile)
				if err != nil {
					return err
				}
				rawCode = string(b)
			} else {
				return fmt.Errorf("provide --file <path> or --staged")
			}

			scrubbed := scrubber.ScrubText(rawCode)
			if scrubbed.RedactionCount > 0 {
				fmt.Fprintf(os.Stderr, "[scrubber] Redacted %d secret(s) locally before transmission (%s)\n",
					scrubbed.RedactionCount, strings.Join(scrubbed.MatchedRules, ", "))
			}

			api := client.New(getGatewayURL(gatewayURL))
			report, err := api.StreamAudit(context.Background(), projectSlug, scrubbed.Text, func(ev client.SSEEvent) {
				if !ciMode || ev.Event == "node_started" || ev.Event == "rate_limit_wait" {
					fmt.Printf("[sse] %s: %s\n", ev.Event, ev.Raw)
				}
			})
			if err != nil {
				return err
			}

			fmt.Printf("\n=== SpecForge Audit Report ===\nStatus: %s | Score: %d/100 | Model: %s | CacheHit: %v | Fallback: %v\n",
				report.Status, report.ComplianceScore, report.Telemetry.ModelUsed, report.Telemetry.CacheHit, report.Telemetry.FallbackUsed)
			for _, v := range report.Violations {
				fmt.Printf("- [%s] %s: %s\n  Fix: %s\n", v.Severity, v.RuleViolated, v.Explanation, v.SuggestedFix)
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
	auditCmd.Flags().BoolVar(&ciMode, "ci", false, "Exit with code 1 on FAIL/BLOCKER")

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

	rootCmd.AddCommand(tuiCmd, auditCmd, indexCmd, doctorCmd)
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
