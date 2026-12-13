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

const GRAPH_NODES = [
  "RetrieveSpec",
  "AuditCodeDiff",
  "GeneratePatchAndTests",
  "FinalizePassReport",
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
          State Graph Execution
        </div>

        {telemetry && (
          <div className="inline-flex flex-wrap items-center gap-2 rounded-full border border-slate-700 bg-slate-950 px-3 py-1 text-[11px] text-slate-300">
            <Cpu className="h-3 w-3 text-emerald-400" />
            <span>{telemetry.model_used}</span>
            <span>·</span>
            <span>{telemetry.tool_calls} tool calls</span>
            <span>·</span>
            <span>{telemetry.tokens_used} tokens</span>
            <span>·</span>
            <span>{telemetry.latency_ms}ms</span>
            {telemetry.cache_hit && (
              <span className="rounded bg-emerald-500/20 px-1.5 text-emerald-300">
                Cache Hit
              </span>
            )}
            {telemetry.fallback_used && (
              <span className="rounded bg-amber-500/20 px-1.5 text-amber-300">
                Fallback Used
              </span>
            )}
            {telemetry.redactions > 0 && (
              <span className="inline-flex items-center gap-1 rounded bg-rose-500/20 px-1.5 text-rose-300">
                <ShieldCheck className="h-3 w-3" />
                {telemetry.redactions} scrubbed
              </span>
            )}
          </div>
        )}
      </div>

      {rateLimitWaitMs > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-xs text-amber-300">
          Gemini RPM limiter paced request ({rateLimitWaitMs}ms wait)
        </div>
      )}

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {GRAPH_NODES.map((node) => {
          const active = visitedNodes.includes(node);
          return (
            <div
              key={node}
              className={`rounded-lg border px-2.5 py-2 text-center text-xs font-medium transition ${
                active
                  ? "border-indigo-500/60 bg-indigo-500/15 text-indigo-200"
                  : "border-slate-800 bg-slate-950/60 text-slate-500"
              }`}
            >
              {node}
            </div>
          );
        })}
      </div>

      <button
        type="button"
        onClick={() => setTraceOpen((prev) => !prev)}
        className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300 hover:text-white"
      >
        {traceOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        Agent Trace ({spans.length} spans · {chunks.length} retrieved chunks)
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
              <span>Chunk: {c.section}</span>
              <span className="font-mono">sim={c.similarity_score} · rrf={c.rrf_score}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
