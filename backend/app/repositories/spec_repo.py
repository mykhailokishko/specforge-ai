from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, text

from app.core.config import settings
from app.core.database import get_session_factory
from app.domain.models import Project, SpecChunk
from app.domain.schemas import ProjectOut
from app.services.chunker import chunk_markdown
from app.services.embedder import deterministic_embed, embed_texts

_WORD_RE = re.compile(r"[a-zA-Z0-9_]+")
_CODE_STOPWORDS = frozenset(
    {
        "def", "return", "str", "int", "float", "bool", "list", "dict", "tuple",
        "from", "import", "pass", "none", "true", "false", "if", "else", "raise",
        "class", "self", "async", "await", "len", "and", "or", "not", "in", "is",
    }
)


def _build_or_tsquery(query: str, max_terms: int = 16) -> str:
    tokens = []
    seen: set[str] = set()
    for w in _WORD_RE.findall(query.lower()):
        if len(w) >= 3 and w not in _CODE_STOPWORDS and w not in seen:
            seen.add(w)
            tokens.append(w)
        if len(tokens) >= max_terms:
            break
    return " | ".join(tokens)


@dataclass
class RetrievedChunk:
    chunk_id: str
    section_title: str
    content: str
    similarity_score: float
    rrf_score: float


def _cosine_sim(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def hybrid_rrf_score_in_memory(
    query: str,
    query_vec: list[float],
    chunks: list[tuple[str, str, str, list[float]]],
    top_k: int = 5,
    threshold: float | None = None,
) -> list[RetrievedChunk]:
    """Pure-Python Hybrid RRF (cosine + keyword overlap) matching the PostgreSQL SQL logic."""
    min_sim = threshold if threshold is not None else 0.16
    q_words = {w for w in _WORD_RE.findall(query.lower()) if w not in _CODE_STOPWORDS and len(w) >= 3}

    vec_scored: list[tuple[int, float]] = []
    fts_scored: list[tuple[int, float]] = []
    for idx, (_cid, title, content, emb) in enumerate(chunks):
        sim = _cosine_sim(query_vec, emb)
        vec_scored.append((idx, sim))
        c_words = {
            w for w in _WORD_RE.findall((title + " " + content).lower()) if w not in _CODE_STOPWORDS and len(w) >= 3
        }
        overlap = len(q_words & c_words)
        fts_scored.append((idx, float(overlap)))

    vec_ranked = {idx: rank + 1 for rank, (idx, _) in enumerate(sorted(vec_scored, key=lambda x: x[1], reverse=True))}
    fts_ranked = {idx: rank + 1 for rank, (idx, _) in enumerate(sorted(fts_scored, key=lambda x: x[1], reverse=True))}
    sim_map = dict(vec_scored)
    fts_map = dict(fts_scored)

    results: list[RetrievedChunk] = []
    for idx, (cid, title, content, _) in enumerate(chunks):
        sim = sim_map[idx]
        kw_hits = fts_map[idx]
        # Keep chunk if cosine similarity meets threshold OR exact domain keyword rescue (>=1 domain term)
        if sim < min_sim and kw_hits < 1.0:
            continue
        rrf = (1.0 / (60.0 + vec_ranked[idx])) + (1.0 / (60.0 + fts_ranked[idx]))
        results.append(
            RetrievedChunk(
                chunk_id=cid,
                section_title=title,
                content=content,
                similarity_score=round(sim, 4),
                rrf_score=round(rrf, 6),
            )
        )

    results.sort(key=lambda r: r.rrf_score, reverse=True)
    return results[:top_k]


class InMemorySpecRepository:
    """Fast in-memory store used in unit tests and offline evals."""

    def __init__(self) -> None:
        self.projects: dict[str, ProjectOut] = {}
        self.chunks: dict[str, list[tuple[str, str, str, list[float]]]] = {}

    async def upsert_project(self, slug: str, name: str, description: str, spec_text: str) -> ProjectOut:
        parsed = chunk_markdown(spec_text)
        vectors = [deterministic_embed(c.content) for c in parsed]
        pid = str(uuid.uuid4())
        out = ProjectOut(id=pid, slug=slug, name=name, description=description, chunk_count=len(parsed))
        self.projects[slug] = out
        self.chunks[slug] = [
            (str(uuid.uuid4()), c.section_title, c.content, v) for c, v in zip(parsed, vectors)
        ]
        return out

    async def list_projects(self) -> list[ProjectOut]:
        return list(self.projects.values())

    async def hybrid_search(
        self, project_slug: str, query: str, top_k: int = 5, threshold: float | None = None
    ) -> list[RetrievedChunk]:
        items = self.chunks.get(project_slug, [])
        if not items:
            return []
        q_vec = deterministic_embed(query)
        return hybrid_rrf_score_in_memory(query, q_vec, items, top_k=top_k, threshold=threshold)


class PostgresSpecRepository:
    """PostgreSQL 16 Hybrid Search repository (pgvector HNSW + tsvector GIN with RRF)."""

    async def upsert_project(
        self, slug: str, name: str, description: str, spec_text: str, allow_remote_embed: bool = True
    ) -> ProjectOut:
        parsed = chunk_markdown(spec_text)
        vectors = await embed_texts([c.content for c in parsed], allow_remote=allow_remote_embed)
        factory = get_session_factory()
        async with factory() as session:
            existing = await session.scalar(select(Project).where(Project.slug == slug))
            if existing:
                existing.name = name
                existing.description = description
                project = existing
                await session.execute(
                    text("DELETE FROM spec_chunks WHERE project_id = :pid"),
                    {"pid": str(project.id)},
                )
            else:
                project = Project(slug=slug, name=name, description=description)
                session.add(project)
                await session.flush()

            for c, vec in zip(parsed, vectors):
                chunk = SpecChunk(
                    project_id=project.id,
                    chunk_index=c.index,
                    section_title=c.section_title,
                    content=c.content,
                    embedding=vec,
                )
                session.add(chunk)
            await session.flush()
            await session.execute(
                text(
                    "UPDATE spec_chunks SET search_tsv = to_tsvector('english', section_title || ' ' || content) "
                    "WHERE project_id = :pid"
                ),
                {"pid": str(project.id)},
            )
            await session.commit()
            return ProjectOut(
                id=str(project.id),
                slug=project.slug,
                name=project.name,
                description=project.description,
                chunk_count=len(parsed),
            )

    async def list_projects(self) -> list[ProjectOut]:
        factory = get_session_factory()
        async with factory() as session:
            rows = (await session.execute(select(Project).order_by(Project.created_at.desc()))).scalars().all()
            out: list[ProjectOut] = []
            for p in rows:
                cnt = await session.scalar(
                    select(func.count()).select_from(SpecChunk).where(SpecChunk.project_id == p.id)
                )
                out.append(
                    ProjectOut(
                        id=str(p.id),
                        slug=p.slug,
                        name=p.name,
                        description=p.description,
                        chunk_count=int(cnt or 0),
                    )
                )
            return out

    async def hybrid_search(
        self, project_slug: str, query: str, top_k: int = 5, threshold: float | None = None
    ) -> list[RetrievedChunk]:
        min_sim = threshold if threshold is not None else settings.similarity_threshold
        q_vecs = await embed_texts([query], allow_remote=True)
        q_vec_str = "[" + ",".join(f"{x:.6f}" for x in q_vecs[0]) + "]"
        or_query = _build_or_tsquery(query) or "specification"

        sql = text(
            """
            WITH proj AS (
                SELECT id FROM projects WHERE slug = :slug LIMIT 1
            ),
            vec AS (
                SELECT
                    sc.id,
                    sc.section_title,
                    sc.content,
                    1 - (sc.embedding <=> CAST(:qvec AS vector)) AS sim,
                    ROW_NUMBER() OVER (ORDER BY sc.embedding <=> CAST(:qvec AS vector)) AS r_vec
                FROM spec_chunks sc, proj
                WHERE sc.project_id = proj.id
            ),
            fts AS (
                SELECT
                    sc.id,
                    ts_rank_cd(sc.search_tsv, to_tsquery('english', :qtext)) AS fts_rank,
                    ROW_NUMBER() OVER (ORDER BY ts_rank_cd(sc.search_tsv, to_tsquery('english', :qtext)) DESC) AS r_fts
                FROM spec_chunks sc, proj
                WHERE sc.project_id = proj.id
            )
            SELECT
                vec.id::text AS chunk_id,
                vec.section_title,
                vec.content,
                vec.sim AS similarity_score,
                (1.0 / (60.0 + vec.r_vec) + 1.0 / (60.0 + fts.r_fts)) AS rrf_score
            FROM vec
            JOIN fts ON vec.id = fts.id
            WHERE vec.sim >= :min_sim OR fts.fts_rank > 0.01
            ORDER BY rrf_score DESC
            LIMIT :top_k
            """
        )

        factory = get_session_factory()
        async with factory() as session:
            rows = (
                await session.execute(
                    sql,
                    {"slug": project_slug, "qvec": q_vec_str, "qtext": or_query, "min_sim": min_sim, "top_k": top_k},
                )
            ).mappings().all()

            if not rows and settings.gemini_api_key:
                fallback_sql = text(
                    """
                    SELECT
                        sc.id::text AS chunk_id,
                        sc.section_title,
                        sc.content,
                        0.50 AS similarity_score,
                        0.01 AS rrf_score
                    FROM spec_chunks sc
                    JOIN projects p ON sc.project_id = p.id
                    WHERE p.slug = :slug
                    ORDER BY sc.chunk_index ASC
                    LIMIT :top_k
                    """
                )
                rows = (
                    await session.execute(fallback_sql, {"slug": project_slug, "top_k": top_k})
                ).mappings().all()

        return [
            RetrievedChunk(
                chunk_id=str(r["chunk_id"]),
                section_title=str(r["section_title"]),
                content=str(r["content"]),
                similarity_score=round(float(r["similarity_score"]), 4),
                rrf_score=round(float(r["rrf_score"]), 6),
            )
            for r in rows
        ]
