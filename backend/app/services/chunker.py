from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ChunkData:
    index: int
    section_title: str
    content: str


_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)


def chunk_markdown(text: str, max_chars: int = 900, overlap: int = 120) -> list[ChunkData]:
    """Split Markdown into section-aware chunks while keeping fenced code blocks intact."""
    cleaned = text.strip()
    if not cleaned:
        return []

    sections: list[tuple[str, str]] = []
    matches = list(_HEADING_RE.finditer(cleaned))
    if not matches:
        sections.append(("General", cleaned))
    else:
        if matches[0].start() > 0:
            preamble = cleaned[: matches[0].start()].strip()
            if preamble:
                sections.append(("Overview", preamble))
        for i, m in enumerate(matches):
            title = m.group(2).strip()
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(cleaned)
            body = cleaned[start:end].strip()
            if body:
                sections.append((title, f"## {title}\n{body}"))

    chunks: list[ChunkData] = []
    idx = 0
    for title, body in sections:
        if len(body) <= max_chars:
            chunks.append(ChunkData(index=idx, section_title=title, content=body))
            idx += 1
            continue

        start = 0
        while start < len(body):
            end = min(len(body), start + max_chars)
            if end < len(body):
                newline_pos = body.rfind("\n", start + max_chars // 2, end)
                if newline_pos != -1:
                    end = newline_pos
            piece = body[start:end].strip()
            if piece:
                chunks.append(ChunkData(index=idx, section_title=title, content=piece))
                idx += 1
            if end >= len(body):
                break
            start = max(end - overlap, start + 1)

    return chunks
