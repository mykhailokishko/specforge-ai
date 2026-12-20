import type { AuditStatus } from "../types/audit";

export interface SessionGraphNode {
  session_id: string;
  parent_session_id: string | null;
  project_slug: string;
  status: AuditStatus;
  compliance_score: number;
  label: string;
  created_at: number;
}

export interface OrderedSessionNode {
  node: SessionGraphNode;
  depth: number;
}

const STORAGE_KEY = "specforge_session_graph_v1";
const OWNER_KEY = "specforge_owner_id_v1";
const MAX_NODES = 40;

export function getOrCreateBrowserOwnerId(): string {
  try {
    const existing = localStorage.getItem(OWNER_KEY);
    if (existing) return existing;
    const generated =
      typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
        ? crypto.randomUUID()
        : `anon-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
    localStorage.setItem(OWNER_KEY, generated);
    return generated;
  } catch {
    return "anon-ephemeral";
  }
}

export function loadSessionGraph(): SessionGraphNode[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (n): n is SessionGraphNode =>
        Boolean(n) &&
        typeof n.session_id === "string" &&
        typeof n.project_slug === "string" &&
        typeof n.status === "string" &&
        typeof n.compliance_score === "number" &&
        typeof n.label === "string" &&
        typeof n.created_at === "number",
    );
  } catch {
    return [];
  }
}

export function saveSessionGraph(nodes: SessionGraphNode[]): SessionGraphNode[] {
  const trimmed = [...nodes]
    .sort((a, b) => a.created_at - b.created_at)
    .slice(-MAX_NODES);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // Ignore storage quota errors in restricted browsing modes.
  }
  return trimmed;
}

export function addSessionNode(
  existing: SessionGraphNode[],
  node: SessionGraphNode,
): SessionGraphNode[] {
  const deduped = existing.filter((n) => n.session_id !== node.session_id);
  return saveSessionGraph([...deduped, node]);
}

export function clearSessionGraph(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Ignore storage errors.
  }
}

export function makeSessionLabel(codeOrTask: string, fallbackSlug: string): string {
  const firstLine =
    codeOrTask
      .split(/\r?\n/)
      .map((line) => line.trim())
      .find(Boolean) ?? fallbackSlug;
  return firstLine.length > 36 ? `${firstLine.slice(0, 35)}…` : firstLine;
}

/** Order nodes as a depth-first graph (roots newest-first, children oldest-first). */
export function orderSessionGraph(nodes: SessionGraphNode[]): OrderedSessionNode[] {
  const byId = new Map<string, SessionGraphNode>();
  const children = new Map<string, SessionGraphNode[]>();
  for (const n of nodes) {
    byId.set(n.session_id, n);
  }

  const roots: SessionGraphNode[] = [];
  for (const n of nodes) {
    if (n.parent_session_id && byId.has(n.parent_session_id)) {
      const list = children.get(n.parent_session_id) ?? [];
      list.push(n);
      children.set(n.parent_session_id, list);
    } else {
      roots.push(n);
    }
  }

  roots.sort((a, b) => b.created_at - a.created_at);
  for (const list of children.values()) {
    list.sort((a, b) => a.created_at - b.created_at);
  }

  const ordered: OrderedSessionNode[] = [];
  const visited = new Set<string>();
  const visit = (node: SessionGraphNode, depth: number) => {
    if (visited.has(node.session_id)) return;
    visited.add(node.session_id);
    ordered.push({ node, depth: Math.min(depth, 4) });
    for (const child of children.get(node.session_id) ?? []) {
      visit(child, depth + 1);
    }
  };

  for (const root of roots) {
    visit(root, 0);
  }
  return ordered;
}
