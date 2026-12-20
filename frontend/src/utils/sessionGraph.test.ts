import { describe, expect, it } from "vitest";
import {
  makeSessionLabel,
  orderSessionGraph,
  type SessionGraphNode,
} from "./sessionGraph";

describe("sessionGraph", () => {
  it("orders roots newest-first and nests child branches under their parent", () => {
    const nodes: SessionGraphNode[] = [
      {
        session_id: "root-1",
        parent_session_id: null,
        project_slug: "payment-idempotency-api",
        status: "FAIL",
        compliance_score: 40,
        label: "def pay(amount: float):",
        created_at: 100,
      },
      {
        session_id: "child-1a",
        parent_session_id: "root-1",
        project_slug: "payment-idempotency-api",
        status: "WARN",
        compliance_score: 75,
        label: "def pay(amount: Decimal):",
        created_at: 120,
      },
      {
        session_id: "child-1b",
        parent_session_id: "child-1a",
        project_slug: "payment-idempotency-api",
        status: "PASS",
        compliance_score: 100,
        label: "def pay(idempotency_key: str, ...):",
        created_at: 140,
      },
      {
        session_id: "root-2",
        parent_session_id: null,
        project_slug: "task-tracker-api",
        status: "NEEDS_CLARIFICATION",
        compliance_score: 45,
        label: "Add user profile endpoint",
        created_at: 200,
      },
    ];

    const ordered = orderSessionGraph(nodes);
    expect(ordered.map((x) => [x.node.session_id, x.depth])).toEqual([
      ["root-2", 0],
      ["root-1", 0],
      ["child-1a", 1],
      ["child-1b", 2],
    ]);
  });

  it("handles missing parent_session_id gracefully as root", () => {
    const nodes: SessionGraphNode[] = [
      {
        session_id: "orphan",
        parent_session_id: "deleted-parent",
        project_slug: "jwt-auth-middleware",
        status: "WARN",
        compliance_score: 80,
        label: "verify_token()",
        created_at: 300,
      },
    ];

    const ordered = orderSessionGraph(nodes);
    expect(ordered).toHaveLength(1);
    expect(ordered[0].depth).toBe(0);
  });

  it("truncates long labels cleanly", () => {
    const longLine = "\n  def very_long_payment_handler_function_name_with_many_params(a, b, c):  ";
    const label = makeSessionLabel(longLine, "payment-idempotency-api");
    expect(label.endsWith("…")).toBe(true);
    expect(label.length).toBeLessThanOrEqual(36);
  });
});
