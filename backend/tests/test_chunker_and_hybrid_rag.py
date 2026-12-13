from app.repositories.spec_repo import InMemorySpecRepository, _build_or_tsquery
from app.services.chunker import chunk_markdown
from app.services.seed import DEMO_PAYMENT_SPEC


def test_build_or_tsquery_extracts_domain_terms():
    q = _build_or_tsquery("def process_payment(order_id: str, amount: float): return httpx.get(url)")
    assert " | " in q
    assert "process_payment" in q
    assert "float" not in q.split(" | ")


def test_chunk_markdown_preserves_sections():
    chunks = chunk_markdown(DEMO_PAYMENT_SPEC, max_chars=350, overlap=50)
    assert len(chunks) >= 4
    titles = {c.section_title for c in chunks}
    assert any("Idempotency" in t for t in titles)


async def test_hybrid_rag_exact_keyword_rescue_and_threshold_gating():
    repo = InMemorySpecRepository()
    await repo.upsert_project("payment", "Payment", "desc", DEMO_PAYMENT_SPEC)

    # Exact term query should retrieve idempotency chunk
    hits = await repo.hybrid_search("payment", "idempotency_key SELECT FOR UPDATE", top_k=3)
    assert len(hits) >= 1
    assert any("idempotency" in h.content.lower() for h in hits)

    # Completely unrelated out-of-spec query should return 0 chunks under threshold
    unrelated = await repo.hybrid_search("payment", "quantum entanglement photon spin", top_k=3, threshold=0.72)
    assert unrelated == []
