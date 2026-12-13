from app.agent.graph import SpecAuditStateGraph
from app.repositories.session_repo import InMemorySessionRepository
from app.repositories.spec_repo import InMemorySpecRepository
from app.services.seed import DEMO_PAYMENT_SPEC


async def test_state_graph_branches_on_violations_and_saves_checkpoints():
    spec_repo = InMemorySpecRepository()
    sess_repo = InMemorySessionRepository()
    await spec_repo.upsert_project("payment-idempotency-api", "Payment", "", DEMO_PAYMENT_SPEC)

    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=sess_repo)

    # Buggy code -> must visit GeneratePatchAndTests
    buggy = "def process_payment(order_id: str, amount: float):\n    return {'ok': True}"
    report_fail, visited_fail = await graph.run_once("payment-idempotency-api", buggy)
    assert report_fail.status == "FAIL"
    assert "GeneratePatchAndTests" in visited_fail
    assert len(sess_repo.checkpoints[report_fail.session_id]) == 2

    # Clean code -> skips GeneratePatchAndTests
    clean = (
        "from decimal import Decimal\n"
        "def process_payment(idempotency_key: str, amount: Decimal):\n"
        "    if amount <= 0:\n"
        "        raise ValueError('invalid')\n"
        "    # SELECT FOR UPDATE on idempotency_key\n"
        "    return {'ok': True}\n"
    )
    report_pass, visited_pass = await graph.run_once("payment-idempotency-api", clean)
    assert report_pass.status == "PASS"
    assert "GeneratePatchAndTests" not in visited_pass


async def test_out_of_spec_meaningful_text_and_step4_trace_span():
    spec_repo = InMemorySpecRepository()
    sess_repo = InMemorySessionRepository()
    await spec_repo.upsert_project("payment-idempotency-api", "Payment", "", DEMO_PAYMENT_SPEC)

    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=sess_repo)
    unrelated_text = "Photosynthesis converts sunlight into chemical energy in plant chloroplasts."
    frames = [frame async for frame in graph.run_stream("payment-idempotency-api", unrelated_text)]

    assert any('"node": "FinalizePassReport"' in f for f in frames if f.startswith("event: trace_span"))
    report, visited = await graph.run_once("payment-idempotency-api", unrelated_text)
    assert report.not_in_spec is True
    assert report.status == "WARN"
    assert report.violations == []
    assert visited == ["RetrieveSpec", "AuditCodeDiff", "FinalizePassReport"]


async def test_underspecified_feature_idea_returns_needs_clarification():
    from app.services.seed import DEMO_TASK_TRACKER_SPEC

    spec_repo = InMemorySpecRepository()
    sess_repo = InMemorySessionRepository()
    await spec_repo.upsert_project("task-tracker-api", "Task Tracker API", "", DEMO_TASK_TRACKER_SPEC)

    graph = SpecAuditStateGraph(spec_repo=spec_repo, session_repo=sess_repo)
    idea = "хочу таск трекер\n1. буде sql захист\n2. я буду класно та зручно записувати"
    report, _ = await graph.run_once("task-tracker-api", idea)
    assert report.status == "NEEDS_CLARIFICATION"
    assert report.compliance_score < 70
    assert len(report.clarifying_questions) >= 3
