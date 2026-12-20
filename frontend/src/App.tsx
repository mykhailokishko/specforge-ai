import { Check, CheckCircle2, Copy, ExternalLink, HelpCircle, Mail, Shield, Terminal } from "lucide-react";
import { useEffect, useState } from "react";
import {
  getSessionDetail,
  listProjects,
  sendFollowUpChat,
  streamAudit,
  upsertProject,
} from "./api/client";
import { AgentTracePanel } from "./components/AgentTracePanel";
import { AuditReportCard } from "./components/AuditReportCard";
import { DeveloperHelpModal } from "./components/DeveloperHelpModal";
import { FollowUpChat } from "./components/FollowUpChat";
import { SessionGraphBar } from "./components/SessionGraphBar";
import { SpecPanel } from "./components/SpecPanel";
import { DEMO_PRESETS, type DemoPreset } from "./data/demoPresets";
import {
  addSessionNode,
  clearSessionGraph,
  getOrCreateBrowserOwnerId,
  loadSessionGraph,
  makeSessionLabel,
  orderSessionGraph,
  type SessionGraphNode,
} from "./utils/sessionGraph";
import type {
  AuditReport,
  ChatTurn,
  ProjectOut,
  RetrievedChunkEvent,
  TraceSpan,
} from "./types/audit";

const DEMO_BUGGY_CODE = DEMO_PRESETS[0].code;

const FALLBACK_PROJECTS: ProjectOut[] = [
  {
    id: "fallback-payment",
    slug: "payment-idempotency-api",
    name: "Payment Idempotency API",
    description: "FinTech payment gateway spec",
    chunk_count: 4,
  },
  {
    id: "fallback-auth",
    slug: "jwt-auth-middleware",
    name: "JWT Auth Middleware",
    description: "JWT exp/aud & IDOR ownership spec",
    chunk_count: 2,
  },
  {
    id: "fallback-tasks",
    slug: "task-tracker-api",
    name: "Task Tracker API",
    description: "Task management RBAC & validation spec",
    chunk_count: 3,
  },
  {
    id: "fallback-webhook",
    slug: "webhook-ingestion-service",
    name: "Webhook Ingestion Service",
    description: "HMAC, replay protection & SSRF spec",
    chunk_count: 2,
  },
];

export function App() {
  const [projects, setProjects] = useState<ProjectOut[]>(FALLBACK_PROJECTS);
  const [selectedSlug, setSelectedSlug] = useState("payment-idempotency-api");
  const [codeInput, setCodeInput] = useState(DEMO_BUGGY_CODE);
  const [customSpec, setCustomSpec] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [apiConnected, setApiConnected] = useState<boolean | null>(null);
  const [errorMsg, setErrorMsg] = useState("");

  const [visitedNodes, setVisitedNodes] = useState<string[]>([]);
  const [spans, setSpans] = useState<TraceSpan[]>([]);
  const [chunks, setChunks] = useState<RetrievedChunkEvent[]>([]);
  const [rateLimitWaitMs, setRateLimitWaitMs] = useState(0);
  const [report, setReport] = useState<AuditReport | null>(null);
  const [chatTurns, setChatTurns] = useState<ChatTurn[]>([]);
  const [helpOpen, setHelpOpen] = useState(false);
  const [copiedQuick, setCopiedQuick] = useState<string | null>(null);
  const [sessionNodes, setSessionNodes] = useState<SessionGraphNode[]>(() => loadSessionGraph());
  const [branchParentId, setBranchParentId] = useState<string | null>(null);
  const [loadingSessionId, setLoadingSessionId] = useState<string | null>(null);

  const orderedSessionNodes = orderSessionGraph(sessionNodes);

  const syncSessionUrl = (sessionId: string | null) => {
    try {
      const url = new URL(window.location.href);
      if (sessionId) {
        url.searchParams.set("session", sessionId);
      } else {
        url.searchParams.delete("session");
      }
      window.history.replaceState({}, "", url.toString());
    } catch {
      // Ignore history errors.
    }
  };

  const handleSelectSession = async (sessionId: string) => {
    setLoadingSessionId(sessionId);
    setErrorMsg("");
    try {
      const detail = await getSessionDetail(sessionId);
      setSelectedSlug(detail.project_slug);
      setCodeInput(detail.code_or_task);
      setVisitedNodes(detail.visited_nodes);
      setSpans(detail.trace_spans);
      setChunks([]);
      setChatTurns(detail.chat_history);
      if (detail.final_report) {
        setReport(detail.final_report);
      } else {
        setReport(null);
      }
      setBranchParentId(detail.session_id);
      syncSessionUrl(detail.session_id);
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? `${err.message} (if the backend restarted in memory mode, that session may be gone)`
          : "Failed to restore session",
      );
    } finally {
      setLoadingSessionId(null);
    }
  };

  const handleStartNewRoot = () => {
    setBranchParentId(null);
    syncSessionUrl(null);
  };

  const handleClearHistory = () => {
    clearSessionGraph();
    setSessionNodes([]);
    setBranchParentId(null);
    syncSessionUrl(null);
  };

  const quickCopy = async (id: string, cmd: string) => {
    await navigator.clipboard.writeText(cmd);
    setCopiedQuick(id);
    setTimeout(() => setCopiedQuick(null), 1500);
  };

  const refreshProjects = async (): Promise<boolean> => {
    try {
      const items = await listProjects();
      if (items.length > 0) {
        setProjects(items);
        if (!items.some((p) => p.slug === selectedSlug)) {
          setSelectedSlug(items[0].slug);
        }
      }
      setApiConnected(true);
      return items.length > 0;
    } catch (err) {
      setApiConnected(false);
      setErrorMsg(
        err instanceof Error ? err.message : "Could not connect to API server",
      );
      return false;
    }
  };

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let attempts = 0;

    const loadWithRetry = async () => {
      const ok = await refreshProjects();
      if (!ok && !cancelled && attempts < 4) {
        attempts += 1;
        timer = setTimeout(() => void loadWithRetry(), 4000);
      }
    };

    void loadWithRetry();
    // Ensure anonymous browser owner ID exists and restore ?session=<id> if present.
    getOrCreateBrowserOwnerId();
    try {
      const initialSession = new URLSearchParams(window.location.search).get("session");
      if (initialSession) {
        void handleSelectSession(initialSession);
      }
    } catch {
      // Ignore URL parsing errors.
    }
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, []);

  const handleLoadDemo = (preset?: DemoPreset) => {
    const target = preset ?? DEMO_PRESETS[0];
    setSelectedSlug(target.projectSlug);
    setCodeInput(target.code);
    setErrorMsg("");
  };

  const handleIndexSpec = async () => {
    if (!customSpec.trim()) return;
    setErrorMsg("");
    try {
      const created = await upsertProject({
        slug: selectedSlug,
        name: selectedSlug,
        description: "Updated via SpecForge Web UI",
        spec_text: customSpec,
      });
      await refreshProjects();
      setSelectedSlug(created.slug);
      setCustomSpec("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save specification");
    }
  };

  const handleRunAudit = async () => {
    setIsRunning(true);
    setErrorMsg("");
    setVisitedNodes([]);
    setSpans([]);
    setChunks([]);
    setRateLimitWaitMs(0);
    setReport(null);
    setChatTurns([]);

    try {
      const finalRep = await streamAudit(selectedSlug, codeInput, (frame) => {
        if (frame.event === "node_started" && typeof frame.data.node === "string") {
          const nodeName = frame.data.node;
          setVisitedNodes((prev) => (prev.includes(nodeName) ? prev : [...prev, nodeName]));
        } else if (frame.event === "trace_span") {
          setSpans((prev) => [...prev, frame.data as unknown as TraceSpan]);
        } else if (frame.event === "chunk_retrieved") {
          setChunks((prev) => [...prev, frame.data as unknown as RetrievedChunkEvent]);
        } else if (frame.event === "rate_limit_wait" && typeof frame.data.wait_ms === "number") {
          setRateLimitWaitMs(frame.data.wait_ms);
        }
      });
      if (finalRep) {
        setReport(finalRep);
        if (finalRep.session_id) {
          setSessionNodes((prev) =>
            addSessionNode(prev, {
              session_id: finalRep.session_id,
              parent_session_id: branchParentId,
              project_slug: selectedSlug,
              status: finalRep.status,
              compliance_score: finalRep.compliance_score,
              label: makeSessionLabel(codeInput, selectedSlug),
              created_at: Date.now(),
            }),
          );
          setBranchParentId(finalRep.session_id);
          syncSessionUrl(finalRep.session_id);
        }
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Audit failed");
    } finally {
      setIsRunning(false);
    }
  };

  const handleSendChat = async (message: string) => {
    if (!report?.session_id) return;
    setChatTurns((prev) => [...prev, { role: "user", content: message }]);
    try {
      const res = await sendFollowUpChat(report.session_id, message);
      setChatTurns((prev) => [...prev, { role: "assistant", content: res.reply }]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to get reply";
      setChatTurns((prev) => [...prev, { role: "assistant", content: `Error: ${msg}` }]);
    }
  };

  const supportMailto = `mailto:myhaylokishko@gmail.com?subject=${encodeURIComponent("Помилка у <опишіть проблему>")}`;

  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight">SpecForge AI</h1>
              <p className="text-xs text-slate-400">
                Automated specification compliance &amp; code audit assistant
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setHelpOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-indigo-500/40 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-300 transition hover:bg-indigo-500/20"
            >
              <HelpCircle className="h-3.5 w-3.5" />
              CLI / PR Bot / MCP
            </button>
            <a
              href={supportMailto}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-950 px-3 py-1 text-xs font-medium text-slate-200 transition hover:border-indigo-500/50 hover:text-white"
            >
              <Mail className="h-3.5 w-3.5 text-indigo-400" />
              Підтримка
            </a>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                apiConnected === false
                  ? "border-rose-500/30 bg-rose-500/10 text-rose-300"
                  : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
              }`}
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              {isRunning
                ? "Auditing..."
                : apiConnected === false
                  ? "API Offline"
                  : apiConnected === true
                    ? "API Connected"
                    : "Connecting..."}
            </span>
          </div>
        </div>
      </header>

      <SessionGraphBar
        items={orderedSessionNodes}
        activeSessionId={report?.session_id || null}
        branchParentId={branchParentId}
        loadingSessionId={loadingSessionId}
        onSelectSession={(id) => void handleSelectSession(id)}
        onStartNewRoot={handleStartNewRoot}
        onClearHistory={handleClearHistory}
      />

      <main className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 gap-6 p-6 lg:grid-cols-2">
        <SpecPanel
          projects={projects}
          selectedSlug={selectedSlug}
          onSelectSlug={setSelectedSlug}
          codeInput={codeInput}
          onCodeChange={setCodeInput}
          customSpec={customSpec}
          onCustomSpecChange={setCustomSpec}
          onIndexSpec={handleIndexSpec}
          onLoadDemo={handleLoadDemo}
          onRunAudit={handleRunAudit}
          isRunning={isRunning}
        />

        <div className="flex flex-col gap-4">
          {errorMsg && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
              {errorMsg}
            </div>
          )}

          <AgentTracePanel
            visitedNodes={visitedNodes}
            spans={spans}
            chunks={chunks}
            telemetry={report?.telemetry ?? null}
            rateLimitWaitMs={rateLimitWaitMs}
          />

          {!report && !isRunning && (
            <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-6 text-center">
              <p className="text-sm font-medium text-slate-300">
                Click &ldquo;Run Audit&rdquo; to inspect your code
              </p>
              <p className="mt-1 text-xs text-slate-500">
                You&apos;ll see a compliance score, detected issues with suggested fixes,
                generated regression tests, and a follow-up chat.
              </p>
            </div>
          )}

          {report && <AuditReportCard report={report} />}

          {report?.session_id && (
            <FollowUpChat
              sessionId={report.session_id}
              turns={chatTurns}
              onSend={handleSendChat}
            />
          )}
        </div>
      </main>

      <section className="mx-auto w-full max-w-7xl px-6 pb-6">
        <div className="flex flex-col gap-2.5 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-300">
              <Terminal className="h-3.5 w-3.5 text-indigo-400" />
              One-Line Integration (CLI · PR Bot · MCP)
            </span>
            <button
              type="button"
              onClick={() => setHelpOpen(true)}
              className="text-xs font-medium text-indigo-300 hover:underline"
            >
              View all flags &amp; --help →
            </button>
          </div>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
            {[
              {
                id: "q-cli",
                label: "CLI Audit (--ci)",
                cmd: `./bin/specforge audit --ci --project ${selectedSlug} --file evals/sample_buggy.py`,
              },
              {
                id: "q-pr",
                label: "PR Bot (--base-ref)",
                cmd: `cd backend && uv run python -m app.pr_bot --project ${selectedSlug} --base-ref main --fail-on-fail`,
              },
              {
                id: "q-mcp",
                label: "MCP Server (IDE)",
                cmd: "uv run --directory backend python -m app.mcp_server",
              },
            ].map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="text-[11px] font-medium text-slate-400">{item.label}</div>
                  <div className="truncate font-mono text-[11px] text-emerald-300">{item.cmd}</div>
                </div>
                <button
                  type="button"
                  onClick={() => void quickCopy(item.id, item.cmd)}
                  className="shrink-0 rounded border border-slate-700 bg-slate-900 p-1.5 text-slate-300 hover:bg-slate-800"
                  title="Copy command"
                >
                  {copiedQuick === item.id ? (
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="mt-auto border-t border-slate-800/80 bg-slate-900/50 px-6 py-3 text-xs text-slate-400">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
          <span>
            Built by{" "}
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
            GitHub: mykhailokishko/specforge-ai
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </footer>

      <DeveloperHelpModal open={helpOpen} onClose={() => setHelpOpen(false)} />
    </div>
  );
}

export default App;
