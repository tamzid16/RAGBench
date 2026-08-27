from __future__ import annotations
import re
from collections import Counter
from .bm25 import tokenize
from .types import RetrievedChunk


def _retrieved_doc_ids(results: list[RetrievedChunk], k: int) -> list[str]:
    return [r.chunk.document_id for r in results[:k]]


def precision_at_k(results: list[RetrievedChunk], relevant: set[str], k: int) -> float | None:
    if not relevant:
        return None
    ids = _retrieved_doc_ids(results, k)
    return sum(1 for doc_id in ids if doc_id in relevant) / max(k, 1)


def recall_at_k(results: list[RetrievedChunk], relevant: set[str], k: int) -> float | None:
    if not relevant:
        return None
    ids = set(_retrieved_doc_ids(results, k))
    return len(ids & relevant) / len(relevant)


def reciprocal_rank(results: list[RetrievedChunk], relevant: set[str]) -> float | None:
    if not relevant:
        return None
    for idx, result in enumerate(results, 1):
        if result.chunk.document_id in relevant:
            return 1.0 / idx
    return 0.0


def hit_rate(results: list[RetrievedChunk], relevant: set[str], k: int) -> float | None:
    if not relevant:
        return None
    return 1.0 if any(doc_id in relevant for doc_id in _retrieved_doc_ids(results, k)) else 0.0


def token_f1(answer: str, reference: str | None) -> float | None:
    if not reference:
        return None
    a, b = Counter(tokenize(answer)), Counter(tokenize(reference))
    overlap = sum((a & b).values())
    if not a or not b:
        return 0.0
    precision = overlap / sum(a.values())
    recall = overlap / sum(b.values())
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def answer_relevance_heuristic(question: str, answer: str) -> float:
    q, a = set(tokenize(question)), set(tokenize(answer))
    if not q:
        return 0.0
    return min(1.0, len(q & a) / len(q))


def context_utilization_heuristic(answer: str, context: str) -> float:
    a = set(tokenize(answer))
    c = set(tokenize(context))
    return len(a & c) / max(len(a), 1)


def groundedness_heuristic(answer: str, context: str) -> float:
    """Heuristic: fraction of answer sentences with meaningful lexical support in context."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
    if not sentences:
        return 0.0
    context_tokens = set(tokenize(context))
    supported = 0
    for sentence in sentences:
        tokens = set(tokenize(sentence))
        content = {t for t in tokens if len(t) > 3}
        if not content:
            continue
        if len(content & context_tokens) / len(content) >= 0.5:
            supported += 1
    return supported / len(sentences)


def citation_coverage(answer: str, retrieved_count: int) -> float:
    if retrieved_count <= 0:
        return 0.0
    refs = {int(v) for v in re.findall(r"\[(\d+)\]", answer)}
    valid = {v for v in refs if 1 <= v <= retrieved_count}
    return min(1.0, len(valid) / retrieved_count)


def evaluate_question(
    question: str,
    answer: str,
    reference_answer: str | None,
    retrieved: list[RetrievedChunk],
    relevant_document_ids: set[str],
    k: int,
) -> dict[str, float | None]:
    context = "\n".join(r.chunk.text for r in retrieved)
    return {
        "precision_at_k": precision_at_k(retrieved, relevant_document_ids, k),
        "recall_at_k": recall_at_k(retrieved, relevant_document_ids, k),
        "mrr": reciprocal_rank(retrieved, relevant_document_ids),
        "hit_rate": hit_rate(retrieved, relevant_document_ids, k),
        "answer_similarity": token_f1(answer, reference_answer),
        "context_utilization_heuristic": context_utilization_heuristic(answer, context),
        "citation_coverage": citation_coverage(answer, len(retrieved)),
        "groundedness_heuristic": groundedness_heuristic(answer, context),
        "answer_relevance_heuristic": answer_relevance_heuristic(question, answer),
    }
