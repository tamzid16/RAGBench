import re
import uuid
from .types import Chunk, SourceDocument


def _split_boundaries(text: str) -> list[tuple[int, int]]:
    """Paragraph/sentence-ish spans used as preferred chunk boundaries."""
    spans: list[tuple[int, int]] = []
    for match in re.finditer(r"\S(?:.*?\S)?(?=\n\s*\n|$)", text, re.DOTALL):
        spans.append(match.span())
    return spans or [(0, len(text))]


def chunk_document(document: SourceDocument, size: int, overlap: int) -> list[Chunk]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("invalid chunk size/overlap")
    text = document.text.strip()
    if not text:
        return []

    preferred = _split_boundaries(text)
    chunks: list[Chunk] = []
    start = 0
    ordinal = 0
    while start < len(text):
        target_end = min(len(text), start + size)
        end = target_end
        # Prefer a paragraph boundary near the target without creating tiny chunks.
        candidates = [b for _, b in preferred if start + int(size * 0.55) <= b <= target_end]
        if candidates:
            end = max(candidates)
        elif target_end < len(text):
            # Fall back to whitespace boundary.
            space = text.rfind(" ", start + int(size * 0.6), target_end)
            if space > start:
                end = space
        payload = text[start:end].strip()
        if payload:
            chunks.append(
                Chunk(
                    id=str(uuid.uuid4()),
                    document_id=document.id,
                    document_name=document.name,
                    text=payload,
                    start_char=start,
                    end_char=end,
                    ordinal=ordinal,
                )
            )
            ordinal += 1
        if end >= len(text):
            break
        next_start = max(start + 1, end - overlap)
        start = next_start
    return chunks


def chunk_documents(documents: list[SourceDocument], size: int, overlap: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    for doc in documents:
        chunks.extend(chunk_document(doc, size, overlap))
    return chunks
