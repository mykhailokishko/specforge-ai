from __future__ import annotations

import asyncio
import json
import math
import os
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agent.graph import SpecAuditStateGraph  # noqa: E402
from app.repositories.session_repo import InMemorySessionRepository  # noqa: E402
from app.repositories.spec_repo import InMemorySpecRepository  # noqa: E402
from app.services.seed import DEMO_AUTH_SPEC, DEMO_PAYMENT_SPEC  # noqa: E402


async def main() -> int:
    if os.getenv("EVAL_LIVE", "0") != "1":
        os.environ["LLM_PROVIDER"] = "mock"

    cases_path = Path(__file__).resolve().parent / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    spec_repo = InMemorySpecRepository()
    sess_repo = InMemorySessionRepository()
    await spec_repo.upsert_project("payment-idempotency-api", "Payment Idempotency API", "", DEMO_PAYMENT_SPEC)
    await spec_repo.upsert_project("jwt-auth-middleware", "JWT Auth Middleware", "", DEMO_AUTH_SPEC)

    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=sess_repo)

    tp = fp = fn = tn = 0
    guard_ok = guard_total = 0
    latencies_ms: list[float] = []

    for c in cases:
        t0 = time.perf_counter()
        report, _ = await graph.run_once(c["project_slug"], c["code"])
        latencies_ms.append((time.perf_counter() - t0) * 1000)

        has_violation = len(report.violations) > 0
        expected_violation = c["expect_violation"]

        if c["expect_not_in_spec"]:
            guard_total += 1
            if report.not_in_spec:
                guard_ok += 1
        elif expected_violation and has_violation:
            tp += 1
        elif expected_violation and not has_violation:
            fn += 1
            print(f"[MISS] {c['id']} expected violation but got {report.status}")
        elif not expected_violation and has_violation:
            fp += 1
            print(f"[FALSE_POS] {c['id']} unexpected violations: {report.violations}")
        else:
            tn += 1

    recall = tp / max(1, tp + fn)
    precision = tp / max(1, tp + fp)
    fpr = fp / max(1, fp + tn)
    guard_acc = guard_ok / max(1, guard_total)
    sorted_lat = sorted(latencies_ms)
    p95 = sorted_lat[min(len(sorted_lat) - 1, math.ceil(0.95 * len(sorted_lat)) - 1)]

    print(
        f"\n=== SpecForge Eval Summary ({len(cases)} cases) ===\n"
        f"Recall:               {recall:.2%} ({tp}/{tp + fn})\n"
        f"Precision:            {precision:.2%}\n"
        f"False Positive Rate:  {fpr:.2%} ({fp}/{fp + tn})\n"
        f"Hallucination Guard:  {guard_acc:.2%} ({guard_ok}/{guard_total})\n"
        f"P95 Latency:          {p95:.1f} ms"
    )

    if recall < 0.90 or fpr > 0.10 or guard_acc < 1.0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
