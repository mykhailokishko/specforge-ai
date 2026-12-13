import { Play, Sparkles, Upload } from "lucide-react";
import type { ProjectOut } from "../types/audit";

interface SpecPanelProps {
  projects: ProjectOut[];
  selectedSlug: string;
  onSelectSlug: (slug: string) => void;
  codeInput: string;
  onCodeChange: (val: string) => void;
  customSpec: string;
  onCustomSpecChange: (val: string) => void;
  onIndexSpec: () => Promise<void>;
  onLoadDemo: () => void;
  onRunAudit: () => Promise<void>;
  isRunning: boolean;
}

export function SpecPanel({
  projects,
  selectedSlug,
  onSelectSlug,
  codeInput,
  onCodeChange,
  customSpec,
  onCustomSpecChange,
  onIndexSpec,
  onLoadDemo,
  onRunAudit,
  isRunning,
}: SpecPanelProps) {
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <label className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Spec Project
          </label>
          <select
            value={selectedSlug}
            onChange={(e) => onSelectSlug(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
          >
            {projects.map((p) => (
              <option key={p.slug} value={p.slug}>
                {p.name} ({p.chunk_count} chunks)
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={onLoadDemo}
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-300 hover:bg-indigo-500/20"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Load Demo FinTech Spec &amp; Buggy Code
        </button>
      </div>

      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Code Diff / Feature Request
          </span>
          <span className="text-[11px] text-slate-500">
            Scrubbed by Go Edge Gateway before LLM
          </span>
        </div>
        <textarea
          value={codeInput}
          onChange={(e) => onCodeChange(e.target.value)}
          rows={11}
          placeholder="Paste Python/TS code diff or feature request..."
          className="w-full rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
        />
      </div>

      <details className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
        <summary className="cursor-pointer text-xs font-medium text-slate-300">
          Update / Index Custom Markdown Spec
        </summary>
        <div className="mt-2 flex flex-col gap-2">
          <textarea
            value={customSpec}
            onChange={(e) => onCustomSpecChange(e.target.value)}
            rows={5}
            placeholder="# My API Specification..."
            className="w-full rounded-lg border border-slate-800 bg-slate-950 p-2 font-mono text-xs text-slate-200"
          />
          <button
            type="button"
            onClick={() => void onIndexSpec()}
            className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
          >
            <Upload className="h-3.5 w-3.5" />
            Index Spec into pgvector
          </button>
        </div>
      </details>

      <button
        type="button"
        disabled={isRunning || !codeInput.trim()}
        onClick={() => void onRunAudit()}
        className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
      >
        <Play className="h-4 w-4" />
        {isRunning ? "Running State Graph Audit..." : "Run Spec-Driven Audit"}
      </button>
    </div>
  );
}
