from __future__ import annotations

import hashlib
import math
import re

from app.core.config import settings

EMBED_DIM = 384
_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
_STOPWORDS = frozenset(
    {
        "def", "return", "str", "int", "float", "bool", "list", "dict", "tuple",
        "from", "import", "pass", "none", "true", "false", "if", "else", "raise",
        "class", "self", "async", "await", "len", "and", "or", "not", "in", "is",
    }
)


def deterministic_embed(text: str, dim: int = EMBED_DIM) -> list[float]:
    """Zero-dependency L2-normalized bag-of-ngrams hash embedding for offline/seed use."""
    vec = [0.0] * dim
    tokens = [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) >= 3]
    if not tokens:
        return vec
    for tok in tokens:
        h = int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=8).digest(), "big")
        vec[h % dim] += 1.0
        if len(tok) >= 4:
            for i in range(len(tok) - 2):
                tri = tok[i : i + 3]
                th = int.from_bytes(hashlib.blake2b(tri.encode(), digest_size=8).digest(), "big")
                vec[th % dim] += 0.35
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


async def embed_texts(texts: list[str], allow_remote: bool = True) -> list[list[float]]:
    """Batch embed texts via Gemini embedding-001 when configured, else deterministic fallback."""
    if not texts:
        return []
    if (
        allow_remote
        and settings.llm_provider == "gemini"
        and settings.gemini_api_key
    ):
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.embed_content(
                model=settings.gemini_embedding_model,
                contents=texts,
                config=types.EmbedContentConfig(output_dimensionality=EMBED_DIM),
            )
            if resp.embeddings and len(resp.embeddings) == len(texts):
                return [list(e.values) for e in resp.embeddings if e.values is not None]
        except Exception:
            pass
    return [deterministic_embed(t) for t in texts]
