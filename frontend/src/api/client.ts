import type { AuditReport, ParsedSSEFrame, ProjectOut } from "../types/audit";
import { parseSSEBuffer } from "../utils/sseParser";

const API_BASE =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ??
  "http://localhost:8080";

export async function listProjects(): Promise<ProjectOut[]> {
  const res = await fetch(`${API_BASE}/api/v1/projects`);
  if (!res.ok) {
    throw new Error(`Failed to load projects: HTTP ${res.status}`);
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
    throw new Error(`Failed to index spec: HTTP ${res.status}`);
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
    throw new Error(`Audit stream failed: HTTP ${res.status}`);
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
      if (frame.event === "final_report") {
        finalReport = frame.data as unknown as AuditReport;
      }
    }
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
