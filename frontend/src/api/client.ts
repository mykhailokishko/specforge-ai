import type {
  AuditReport,
  ChatTurn,
  ParsedSSEFrame,
  ProjectOut,
  TraceSpan,
} from "../types/audit";
import { parseSSEBuffer } from "../utils/sseParser";

const API_BASE =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ??
  "http://localhost:8080";

async function readErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const text = await res.text();
    if (!text) return `${fallback}: HTTP ${res.status}`;
    const parsed = JSON.parse(text) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
    return `${fallback}: HTTP ${res.status} (${text.slice(0, 160)})`;
  } catch {
    return `${fallback}: HTTP ${res.status}`;
  }
}

export async function listProjects(): Promise<ProjectOut[]> {
  const res = await fetch(`${API_BASE}/api/v1/projects`);
  if (!res.ok) {
    throw new Error(await readErrorDetail(res, "Failed to load projects"));
  }
  return (await res.json()) as ProjectOut[];
}

export async function upsertProject(payload: {
  slug: string;
  name: string;
  description: string;
  spec_text: string;
}): Promise<ProjectOut> {
  const res = await fetch(`${API_BASE}/api/v1/projects`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(await readErrorDetail(res, "Failed to index spec"));
  }
  return (await res.json()) as ProjectOut;
}

export async function streamAudit(
  projectSlug: string,
  codeOrTask: string,
  onFrame: (frame: ParsedSSEFrame) => void,
): Promise<AuditReport | null> {
  const res = await fetch(`${API_BASE}/api/v1/audits/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({ project_slug: projectSlug, code_or_task: codeOrTask }),
  });

  if (!res.ok || !res.body) {
    throw new Error(await readErrorDetail(res, "Audit stream failed"));
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalReport: AuditReport | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const { frames, remainder } = parseSSEBuffer(buffer);
    buffer = remainder;
    for (const frame of frames) {
      onFrame(frame);
      if (frame.event === "error") {
        const detail =
          typeof frame.data.detail === "string" ? frame.data.detail : "Audit failed on server";
        throw new Error(detail);
      }
      if (frame.event === "final_report") {
        finalReport = frame.data as unknown as AuditReport;
      }
    }
  }

  if (!finalReport) {
    throw new Error("Audit stream ended without a final report (server timeout or connection drop). Please retry.");
  }
  return finalReport;
}

export async function sendFollowUpChat(
  sessionId: string,
  message: string,
): Promise<{ reply: string; model_used: string }> {
  const res = await fetch(`${API_BASE}/api/v1/audits/${sessionId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!res.ok) {
    throw new Error(`Chat failed: HTTP ${res.status}`);
  }
  return (await res.json()) as { reply: string; model_used: string };
}

export interface SessionDetailPayload {
  session_id: string;
  project_slug: string;
  code_or_task: string;
  final_report: AuditReport | null;
  visited_nodes: string[];
  trace_spans: TraceSpan[];
  chat_history: ChatTurn[];
}

export async function getSessionDetail(sessionId: string): Promise<SessionDetailPayload> {
  const res = await fetch(`${API_BASE}/api/v1/audits/${encodeURIComponent(sessionId)}`);
  if (!res.ok) {
    throw new Error(await readErrorDetail(res, "Failed to restore session"));
  }
  return (await res.json()) as SessionDetailPayload;
}
