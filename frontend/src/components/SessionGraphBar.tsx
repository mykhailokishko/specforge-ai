import { GitBranch, Plus, Trash2 } from "lucide-react";
import type { OrderedSessionNode } from "../utils/sessionGraph";

interface SessionGraphBarProps {
  items: OrderedSessionNode[];
  activeSessionId: string | null;
  branchParentId: string | null;
  loadingSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
  onStartNewRoot: () => void;
  onClearHistory: () => void;
}

const BADGE_CLASS: Record<string, string> = {
  PASS: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  WARN: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  FAIL: "border-rose-500/40 bg-rose-500/15 text-rose-300",
  NEEDS_CLARIFICATION: "border-sky-500/40 bg-sky-500/15 text-sky-300",
};

export function SessionGraphBar({
  items,
  activeSessionId,
  branchParentId,
  loadingSessionId,
  onSelectSession,
  onStartNewRoot,
  onClearHistory,
}: SessionGraphBarProps) {
  if (items.length === 0) return null;

  return (
    <section
      aria-label="Session history graph"
      className="mx-auto w-full max-w-7xl px-6 pt-4"
    >
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
            <GitBranch className="h-3.5 w-3.5 text-indigo-400" />
            <span>Your Session Graph</span>
            <span className="rounded-full bg-slate-800 px-2 py-0.5 text-[10px] font-normal text-slate-400">
              {items.length} node{items.length === 1 ? "" : "s"} · stored as pointers in browser
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={onStartNewRoot}
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-[11px] font-medium transition ${
                branchParentId === null
                  ? "border-indigo-500/50 bg-indigo-500/15 text-indigo-200"
                  : "border-slate-700 bg-slate-950 text-slate-300 hover:bg-slate-800"
              }`}
              title="Next audit will start a new root branch instead of chaining under the active session"
            >
              <Plus className="h-3 w-3" />
              New root
            </button>
            <button
              type="button"
              onClick={onClearHistory}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] text-slate-400 transition hover:border-rose-500/40 hover:text-rose-300"
              title="Remove local session pointers from this browser"
            >
              <Trash2 className="h-3 w-3" />
              Clear
            </button>
          </div>
        </div>

        <div className="flex max-h-36 flex-wrap gap-1.5 overflow-y-auto">
          {items.map(({ node, depth }) => {
            const isActive = node.session_id === activeSessionId;
            const isLoading = node.session_id === loadingSessionId;
            const badgeStyle = BADGE_CLASS[node.status] ?? BADGE_CLASS.WARN;
            return (
              <button
                key={node.session_id}
                type="button"
                onClick={() => onSelectSession(node.session_id)}
                disabled={isLoading}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-left text-[11px] transition ${
                  isActive
                    ? "border-indigo-400 bg-indigo-500/20 text-white shadow-sm"
                    : "border-slate-800 bg-slate-950/80 text-slate-300 hover:border-slate-600 hover:bg-slate-900"
                }`}
                style={{ marginLeft: depth > 0 ? `${depth * 10}px` : undefined }}
                title={`${node.project_slug} · ${node.session_id}`}
              >
                {depth > 0 && <span className="text-slate-500">↳</span>}
                <span className={`rounded border px-1 py-0 text-[9px] font-bold ${badgeStyle}`}>
                  {node.status === "NEEDS_CLARIFICATION" ? "CLARIFY" : node.status}
                </span>
                <span className="max-w-[160px] truncate font-mono">
                  {isLoading ? "Loading…" : node.label}
                </span>
                <span className="text-[10px] text-slate-400">{node.compliance_score}</span>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
