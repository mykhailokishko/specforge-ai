export type Severity = "BLOCKER" | "WARNING" | "SUGGESTION";
export type AuditStatus = "PASS" | "WARN" | "FAIL" | "NEEDS_CLARIFICATION";

export interface Violation {
  severity: Severity;
  rule_violated: string;
  explanation: string;
  suggested_fix: string;
  line_hint: string;
}

export interface Telemetry {
  provider: string;
  model_used: string;
  tool_calls: number;
  tokens_used: number;
  latency_ms: number;
  rate_limit_wait_ms: number;
  fallback_used: boolean;
  cache_hit: boolean;
  redactions: number;
}

export interface TraceSpan {
  trace_id: string;
  node: string;
  tool?: string | null;
  similarity_score?: number | null;
  latency_ms: number;
  detail: string;
}

export interface RetrievedChunkEvent {
  section: string;
  similarity_score: number;
  rrf_score: number;
}

export interface AuditReport {
  session_id: string;
  status: AuditStatus;
  compliance_score: number;
  not_in_spec: boolean;
  summary: string;
  violations: Violation[];
  clarifying_questions?: string[];
  generated_tests: string[];
  patch_diff: string;
  telemetry: Telemetry;
}

export interface ProjectOut {
  id: string;
  slug: string;
  name: string;
  description: string;
  chunk_count: number;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ParsedSSEFrame {
  event: string;
  data: Record<string, unknown>;
}
