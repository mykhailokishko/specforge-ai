import { Activity, ChevronDown, ChevronRight, Cpu, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { RetrievedChunkEvent, Telemetry, TraceSpan } from "../types/audit";

interface AgentTracePanelProps {
  visitedNodes: string[];
  spans: TraceSpan[];
  chunks: RetrievedChunkEvent[];
  telemetry: Telemetry | null;
  rateLimitWaitMs: number;
}

const PIPELINE_STEPS = [
  { id: "RetrieveSpec", label: "1. Match Spec" },
  { id: "AuditCodeDiff", label: "2. Analyze Code" },
  { id: "GeneratePatchAndTests", label: "3. Suggest Fixes" },
  { id: "FinalizePassReport", label: "4. Finalize Report" },
];

export function AgentTracePanel({
  visitedNodes,
  spans,
  chunks,
  telemetry,
  rateLimitWaitMs,
}: AgentTracePanelProps) {
  const [traceOpen, setTraceOpen] = useState(false);

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
          <Activity className="h-4 w-4 text-indigo-400" />
          Audit Progress
        </div>

        {telemetry && (
          <div className="inline-flex flex-wrap items-center gap-2 rounded-full border border-slate-700 bg-slate-950 px-3 py-1 text-[11px] text-slate-300">
            <Cpu className="h-3 w-3 text-emerald-400" />
            <span>{telemetry.model_used}</span>
            <span>·</span>
            <span>{telemetry.latency_ms}ms</span>
            {telemetry.cache_hit && (
              <span className="rounded bg-emerald-500/20 px-1.5 text-emerald-300">
                Cached
              </span>
            )}
            {telemetry.fallback_used && (
              <span className="rounded bg-amber-500/20 px-1.5 text-amber-300">
                Fallback
              </span>
            )}
            {telemetry.redactions > 0 && (
              <span className="inline-flex items-center gap-1 rounded bg-rose-500/20 px-1.5 text-rose-300">
                <ShieldCheck className="h-3 w-3" />
                {telemetry.redactions} secret(s) redacted
              </span>
            )}
          </div>
        )}
      </div>

      {rateLimitWaitMs > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-xs text-amber-300">
          Rate limiter paced request ({rateLimitWaitMs}ms) to protect API quota
        </div>
      )}

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {PIPELINE_STEPS.map((step) => {
          const active = visitedNodes.includes(step.id);
          const skipped =
            step.id === "GeneratePatchAndTests" &&
            !active &&
            visitedNodes.includes("FinalizePassReport");
          return (
            <div
              key={step.id}
              className={`rounded-lg border px-2.5 py-2 text-center text-xs font-medium transition ${
                active
                  ? "border-indigo-500/60 bg-indigo-500/15 text-indigo-200"
                  : skipped
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-slate-800 bg-slate-950/60 text-slate-500"
              }`}
            >
              {skipped ? "3. No Fixes Needed" : step.label}
            </div>
          );
        })}
      </div>

      {spans.length > 0 && (
        <>
          <button
            type="button"
            onClick={() => setTraceOpen((prev) => !prev)}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-white"
          >
            {traceOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            Execution Details ({spans.length} steps · {chunks.length} matched rules)
          </button>

          {traceOpen && (
            <div className="flex flex-col gap-2 rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs">
              {spans.map((s) => (
                <div key={s.trace_id} className="flex items-start justify-between gap-2 border-b border-slate-800/70 pb-1.5 last:border-none">
                  <div>
                    <span className="font-semibold text-indigo-300">{s.node}</span>
                    {s.tool && <span className="ml-2 text-slate-400">({s.tool})</span>}
                    <p className="text-slate-400">{s.detail}</p>
                  </div>
                  <span className="shrink-0 font-mono text-slate-500">{s.latency_ms}ms</span>
                </div>
              ))}
              {chunks.map((c, idx) => (
                <div key={`${c.section}-${idx}`} className="flex items-center justify-between text-slate-400">
                  <span>Rule: {c.section}</span>
                  <span className="font-mono">score={c.similarity_score}</span>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
