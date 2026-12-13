import { Check, Copy, ExternalLink, Terminal, X } from "lucide-react";
import { useState } from "react";

interface DeveloperHelpModalProps {
  open: boolean;
  onClose: () => void;
}

interface OneLinerItem {
  id: string;
  title: string;
  subtitle: string;
  command: string;
}

const ONE_LINERS: OneLinerItem[] = [
  {
    id: "cli-audit",
    title: "Go CLI — 1-Line File / CI Audit",
    subtitle: "Scrubs secrets locally, streams SSE, exits 1 on FAIL/BLOCKER (--ci, --json, --staged, --diff-base)",
    command: "./bin/specforge audit --ci --project payment-idempotency-api --file evals/sample_buggy.py",
  },
  {
    id: "cli-tui",
    title: "Go Bubble Tea TUI Dashboard",
    subtitle: "Interactive terminal UI ([Enter] audit, [d] demo snippets, [c] chat, [?] help)",
    command: "./bin/specforge tui",
  },
  {
    id: "cli-diff",
    title: "Go CLI — Branch Diff + JSON",
    subtitle: "Audit changes against main branch and emit machine-readable JSON",
    command: "./bin/specforge audit --project payment-idempotency-api --diff-base main --json",
  },
  {
    id: "cli-projects-chat",
    title: "Go CLI — List Specs & Follow-Up Chat",
    subtitle: "Inspect indexed specs or ask follow-up questions on a session",
    command: "./bin/specforge projects && ./bin/specforge chat <session-id> --message \"How do I fix BLOCKER?\"",
  },
  {
    id: "pr-bot",
    title: "GitHub PR Audit Bot",
    subtitle: "Audits source diffs (--include-path / --exclude-path) and updates PR comment",
    command:
      "cd backend && uv run python -m app.pr_bot --project payment-idempotency-api --base-ref main --include-path backend/app/ --exclude-path tests/ --fail-on-fail",
  },
  {
    id: "mcp-server",
    title: "FastMCP Server (IDE / Claude Code)",
    subtitle: "Exposes 6 tools: list_spec_projects, register_spec, search_spec_rules, audit_code_snippet, audit_local_file, ask_audit_followup",
    command: "uv run --directory backend python -m app.mcp_server",
  },
];

const CLI_FLAGS = [
  { flag: "--project <slug>", desc: "Target specification slug (default: payment-idempotency-api)" },
  { flag: "--file <path>", desc: "Audit a local file with pre-flight secret scrubbing" },
  { flag: "--staged | --diff-base <ref>", desc: "Audit staged changes or git diff <ref>...HEAD" },
  { flag: "--ci | --fail-on-fail", desc: "Exit with code 1 when FAIL or BLOCKER violations are found" },
  { flag: "--json", desc: "Output machine-readable AuditReport JSON (CLI)" },
  { flag: "--include-path / --exclude-path", desc: "Filter PR Bot diff paths (e.g. include backend/app/, exclude tests/)" },
];

export function DeveloperHelpModal({ open, onClose }: DeveloperHelpModalProps) {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  if (!open) return null;

  const handleCopy = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col gap-4 overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 p-5 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-indigo-400" />
            <h2 className="text-sm font-bold text-slate-100">
              CLI, PR Bot &amp; MCP Quick-Start
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close help"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="text-xs leading-relaxed text-slate-300">
          SpecForge AI verifies code, git diffs, and feature plans strictly against selected{" "}
          <code className="text-indigo-300">.md</code> specifications. Run{" "}
          <code className="text-indigo-300">./bin/specforge --help</code> for all flags.
        </p>

        <div className="flex flex-col gap-2.5">
          {ONE_LINERS.map((item) => (
            <div key={item.id} className="rounded-xl border border-slate-800 bg-slate-950/80 p-3">
              <div className="mb-1 flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-indigo-300">{item.title}</span>
                <button
                  type="button"
                  onClick={() => void handleCopy(item.id, item.command)}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-slate-200 hover:bg-slate-800"
                >
                  {copiedId === item.id ? (
                    <Check className="h-3 w-3 text-emerald-400" />
                  ) : (
                    <Copy className="h-3 w-3" />
                  )}
                  {copiedId === item.id ? "Copied" : "Copy"}
                </button>
              </div>
              <p className="mb-1.5 text-[11px] text-slate-400">{item.subtitle}</p>
              <pre className="overflow-x-auto rounded-lg bg-slate-900/90 px-2.5 py-1.5 font-mono text-[11px] text-emerald-300">
                {item.command}
              </pre>
            </div>
          ))}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
          <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Key CLI &amp; PR Bot Flags
          </div>
          <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
            {CLI_FLAGS.map((f) => (
              <div key={f.flag} className="text-[11px]">
                <code className="font-mono font-semibold text-indigo-300">{f.flag}</code>
                <p className="text-slate-400">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 pt-3 text-xs text-slate-400">
          <span>
            Author:{" "}
            <a
              href="https://github.com/mykhailokishko"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 font-medium text-indigo-300 hover:underline"
            >
              Mykhailo Kishko
              <ExternalLink className="h-3 w-3" />
            </a>
          </span>
          <a
            href="https://github.com/mykhailokishko/specforge-ai"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-medium text-indigo-300 hover:underline"
          >
            github.com/mykhailokishko/specforge-ai
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>
    </div>
  );
}
