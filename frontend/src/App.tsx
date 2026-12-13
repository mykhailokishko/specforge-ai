import { CheckCircle2, Shield } from "lucide-react";
import { useEffect, useState } from "react";
import { listProjects, sendFollowUpChat, streamAudit, upsertProject } from "./api/client";
import { AgentTracePanel } from "./components/AgentTracePanel";
import { AuditReportCard } from "./components/AuditReportCard";
import { FollowUpChat } from "./components/FollowUpChat";
import { SpecPanel } from "./components/SpecPanel";
import type {
  AuditReport,
  ChatTurn,
  ProjectOut,
  RetrievedChunkEvent,
  TraceSpan,
} from "./types/audit";

const DEMO_BUGGY_CODE = `from fastapi import APIRouter, Depends, HTTPException
import httpx

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])

WEBHOOK_SECRET = "AIzaSyDemoLeakedKey1234567890abcdefghijkl"


@router.post("")
async def create_payment(
    order_id: str,
    amount: float,
    webhook_url: str | None = None,
    db=Depends(get_db),
):
    # 1. Missing idempotency_key check and SELECT FOR UPDATE lock (double-charge race)
    # 2. Using float for monetary amounts and missing amount > 0 validation
    existing = db.execute(
        f"SELECT * FROM payments WHERE order_id = '{order_id}'"
    ).fetchall()
    if existing:
        return {"status": "duplicate", "count": len(existing)}

    fee = round(amount * 0.029, 2)
    tx = db.execute(
        f"INSERT INTO payments (order_id, amount) VALUES ('{order_id}', {amount + fee})"
    )

    if webhook_url:
        # 3. Unvalidated outbound request (SSRF risk)
        httpx.get(webhook_url, timeout=5.0)

    return {"status": "charged", "total": amount + fee, "tx": tx}


@router.get("")
async def list_payments(db=Depends(get_db)):
    # 4. Unbounded SELECT without LIMIT
    return db.execute("SELECT * FROM payments").fetchall()`;

export function App() {
  const [projects, setProjects] = useState<ProjectOut[]>([]);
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

  const refreshProjects = async () => {
    try {
      const items = await listProjects();
      setProjects(items);
      setApiConnected(true);
      if (items.length > 0 && !items.some((p) => p.slug === selectedSlug)) {
        setSelectedSlug(items[0].slug);
      }
    } catch (err) {
      setApiConnected(false);
      setErrorMsg(
        err instanceof Error ? err.message : "Could not connect to API server",
      );
    }
  };

  useEffect(() => {
    void refreshProjects();
  }, []);

  const handleLoadDemo = () => {
    setSelectedSlug("payment-idempotency-api");
    setCodeInput(DEMO_BUGGY_CODE);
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

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/80 px-6 py-4">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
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
      </header>

      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-6 p-6 lg:grid-cols-2">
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
    </div>
  );
}

export default App;
