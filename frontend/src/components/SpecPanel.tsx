import { CheckCircle2, Play, Sparkles, Upload } from "lucide-react";
import { useState } from "react";
import { DEMO_PRESETS, type DemoPreset } from "../data/demoPresets";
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
  onLoadDemo: (preset?: DemoPreset) => void;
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
  const [savedBanner, setSavedBanner] = useState(false);

  const handleSaveSpec = async () => {
    await onIndexSpec();
    setSavedBanner(true);
    setTimeout(() => setSavedBanner(false), 2500);
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const text = await file.text();
    onCustomSpecChange(text);
  };

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-col gap-1">
          <label className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            1. Choose Specification
          </label>
          <select
            value={selectedSlug}
            onChange={(e) => onSelectSlug(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
          >
            {projects.map((p) => (
              <option key={p.slug} value={p.slug}>
                {p.name} ({p.chunk_count} rules)
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={() => onLoadDemo()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3 py-2 text-xs font-medium text-indigo-300 transition hover:bg-indigo-500/20"
        >
          <Sparkles className="h-3.5 w-3.5" />
          Reset Demo
        </button>
      </div>

      <div className="flex flex-col gap-1.5">
        <span className="text-[11px] font-medium text-slate-400">
          Quick Demo Scenarios (auto-selects matching spec &amp; code):
        </span>
        <div className="flex flex-wrap gap-1.5">
          {DEMO_PRESETS.map((preset) => {
            const badgeColor =
              preset.badge === "PASS"
                ? "text-emerald-300 border-emerald-500/30 bg-emerald-500/10"
                : preset.badge === "WARN"
                  ? "text-amber-300 border-amber-500/30 bg-amber-500/10"
                  : "text-rose-300 border-rose-500/30 bg-rose-500/10";
            return (
              <button
                key={preset.id}
                type="button"
                title={preset.description}
                onClick={() => onLoadDemo(preset)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-950/80 px-2.5 py-1 text-[11px] font-medium text-slate-200 transition hover:border-indigo-500/60 hover:bg-slate-900"
              >
                <span className={`rounded border px-1 py-0.2 text-[9px] font-bold ${badgeColor}`}>
                  {preset.badge}
                </span>
                {preset.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="flex flex-1 flex-col">
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            2. Paste Code or Feature Request
          </span>
          <span className="text-[11px] text-slate-500">
            Secrets &amp; API keys are auto-redacted
          </span>
        </div>
        <textarea
          value={codeInput}
          onChange={(e) => onCodeChange(e.target.value)}
          rows={11}
          placeholder="Paste your code snippet, git diff, or feature description here..."
          className="min-h-[220px] w-full flex-1 rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs leading-relaxed text-slate-200 focus:border-indigo-500 focus:outline-none"
        />
      </div>

      <details className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
        <summary className="cursor-pointer text-xs font-medium text-slate-300 hover:text-white">
          + Add or Update Specification Rules
        </summary>
        <div className="mt-2.5 flex flex-col gap-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-[11px] text-slate-400">
              Supports <code className="text-indigo-300">.md</code> (recommended for heading-based RAG) or{" "}
              <code className="text-slate-300">.txt</code>
            </span>
            <label className="cursor-pointer rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-slate-800">
              Upload .md / .txt
              <input
                type="file"
                accept=".md,.txt,text/markdown,text/plain"
                onChange={(e) => void handleFileUpload(e)}
                className="hidden"
              />
            </label>
          </div>
          <textarea
            value={customSpec}
            onChange={(e) => onCustomSpecChange(e.target.value)}
            rows={5}
            placeholder="# API Specification&#10;&#10;## Security&#10;- All endpoints must validate JWT..."
            className="w-full rounded-lg border border-slate-800 bg-slate-950 p-2.5 font-mono text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          />
          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={!customSpec.trim()}
              onClick={() => void handleSaveSpec()}
              className="inline-flex w-fit items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              Save &amp; Index Specification
            </button>
            {savedBanner && (
              <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Specification saved!
              </span>
            )}
          </div>
        </div>
      </details>

      <button
        type="button"
        disabled={isRunning || !codeInput.trim()}
        onClick={() => void onRunAudit()}
        className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500 disabled:opacity-50"
      >
        <Play className="h-4 w-4" />
        {isRunning ? "Auditing Code..." : "Run Audit"}
      </button>
    </div>
  );
}
