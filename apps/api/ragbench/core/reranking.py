from __future__ import annotations

from .bm25 import tokenize
from .types import RetrievedChunk


class LexicalReranker:
    def score(self, query: str, passages: list[str]) -> list[float]:
        query_tokens = set(tokenize(query))
        scores = []
        for passage in passages:
            passage_tokens = set(tokenize(passage))
            scores.append(len(query_tokens & passage_tokens) / max(len(query_tokens), 1))
        return scores


class CrossEncoderReranker:
    def __init__(self, model_name: str):
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required for the configured cross-encoder reranker"
            ) from exc
        self._model = CrossEncoder(model_name)

    def score(self, query: str, passages: list[str]) -> list[float]:
        values = self._model.predict([(query, passage) for passage in passages])
        return [float(value) for value in values]


def create_reranker(backend: str, model_name: str):
    if backend == "lexical":
        return LexicalReranker()
    if backend == "cross-encoder":
        return CrossEncoderReranker(model_name)
    raise ValueError(f"unknown reranker backend: {backend}")


def rerank(query: str, results: list[RetrievedChunk], reranker, top_k: int) -> list[RetrievedChunk]:
    if not results:
        return []
    scores = reranker.score(query, [result.chunk.text for result in results])
    if len(scores) != len(results):
        raise RuntimeError("reranker returned an unexpected number of scores")
    for result, score in zip(results, scores):
        result.rerank_score = score
    ranked = sorted(
        results,
        key=lambda result: (result.rerank_score if result.rerank_score is not None else float("-inf"), result.score),
        reverse=True,
    )[:top_k]
    for rank, result in enumerate(ranked, 1):
        result.rank = rank
    return ranked
