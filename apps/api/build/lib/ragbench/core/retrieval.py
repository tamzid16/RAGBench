from __future__ import annotations

from .bm25 import BM25Index
from .embeddings import Embedder, cosine_similarity
from .types import Chunk, RetrievedChunk


def _minmax(values: list[float]) -> list[float]:
    if not values:
        return []
    low, high = min(values), max(values)
    if high - low < 1e-12:
        return [1.0 if high > 0 else 0.0 for _ in values]
    return [(value - low) / (high - low) for value in values]


class Retriever:
    def __init__(self, chunks: list[Chunk], embedder: Embedder | None):
        self.chunks = chunks
        self.embedder = embedder
        self.bm25 = BM25Index([chunk.text for chunk in chunks])

    def prepare(self, strategy: str) -> None:
        """Build only the index artifacts required by the selected retrieval strategy."""
        if strategy in {"vector", "hybrid"}:
            self._ensure_embeddings()
        elif strategy != "bm25":
            raise ValueError(f"unknown retrieval strategy: {strategy}")

    def _ensure_embeddings(self) -> None:
        if self.embedder is None:
            raise RuntimeError("vector retrieval requires an embedding backend")
        missing = [chunk for chunk in self.chunks if chunk.embedding is None]
        if not missing:
            return
        vectors = self.embedder.encode([chunk.text for chunk in missing])
        if len(vectors) != len(missing):
            raise RuntimeError("embedding backend returned an unexpected number of vectors")
        for chunk, vector in zip(missing, vectors):
            chunk.embedding = vector

    def retrieve(
        self,
        query: str,
        strategy: str,
        top_k: int,
        threshold: float = 0.0,
        vector_weight: float = 0.6,
        bm25_weight: float = 0.4,
        candidate_k: int | None = None,
    ) -> list[RetrievedChunk]:
        if not self.chunks:
            return []
        if strategy not in {"vector", "bm25", "hybrid"}:
            raise ValueError(f"unknown retrieval strategy: {strategy}")

        vector_raw: list[float]
        if strategy in {"vector", "hybrid"}:
            self._ensure_embeddings()
            query_vector = self.embedder.encode([query])[0]
            vector_raw = [cosine_similarity(query_vector, chunk.embedding or []) for chunk in self.chunks]
        else:
            vector_raw = [0.0] * len(self.chunks)

        bm25_raw = self.bm25.scores(query) if strategy in {"bm25", "hybrid"} else [0.0] * len(self.chunks)
        vector_norm = _minmax(vector_raw)
        bm25_norm = _minmax(bm25_raw)

        results: list[RetrievedChunk] = []
        for index, chunk in enumerate(self.chunks):
            if strategy == "vector":
                score = max(0.0, vector_raw[index])
                vector_score, bm25_score = float(vector_raw[index]), None
            elif strategy == "bm25":
                score = bm25_norm[index]
                vector_score, bm25_score = None, float(bm25_raw[index])
            else:
                weight_sum = vector_weight + bm25_weight
                score = (vector_weight * vector_norm[index] + bm25_weight * bm25_norm[index]) / weight_sum
                vector_score, bm25_score = float(vector_raw[index]), float(bm25_raw[index])

            if score >= threshold:
                results.append(
                    RetrievedChunk(
                        chunk=chunk,
                        score=float(score),
                        vector_score=vector_score,
                        bm25_score=bm25_score,
                    )
                )

        results.sort(key=lambda result: result.score, reverse=True)
        limit = candidate_k or top_k
        limited = results[:limit]
        for rank, result in enumerate(limited, 1):
            result.rank = rank
        return limited
