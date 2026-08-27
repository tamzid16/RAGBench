from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class SourceDocument:
    id: str
    name: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Chunk:
    id: str
    document_id: str
    document_name: str
    text: str
    start_char: int
    end_char: int
    ordinal: int
    embedding: list[float] | None = None


@dataclass(slots=True)
class RetrievedChunk:
    chunk: Chunk
    score: float
    vector_score: float | None = None
    bm25_score: float | None = None
    rerank_score: float | None = None
    rank: int = 0


@dataclass(slots=True)
class EvalQuestion:
    id: str
    question: str
    reference_answer: str | None = None
    relevant_document_ids: set[str] = field(default_factory=set)


@dataclass(slots=True)
class GenerationResult:
    answer: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: float = 0.0
    model: str | None = None
