from __future__ import annotations
import statistics
import time
from typing import Callable
from .chunking import chunk_documents
from .configuration import ExperimentConfig
from .embeddings import create_embedder
from .generation import ExtractiveGenerator, OllamaGenerator
from .metrics import evaluate_question
from .reranking import create_reranker, rerank
from .retrieval import Retriever
from .types import EvalQuestion, SourceDocument


class ExperimentRunner:
    def __init__(
        self,
        config: ExperimentConfig,
        ollama_base_url: str = "http://localhost:11434",
        request_timeout_seconds: float = 90.0,
    ):
        self.config = config
        self.ollama_base_url = ollama_base_url
        self.request_timeout_seconds = request_timeout_seconds

    def run(
        self,
        documents: list[SourceDocument],
        questions: list[EvalQuestion],
        progress: Callable[[int, int], None] | None = None,
    ) -> dict:
        index_started = time.perf_counter()
        chunks = chunk_documents(documents, self.config.chunking.size, self.config.chunking.overlap)
        embedder = (
            create_embedder(self.config.embedding.backend, self.config.embedding.model)
            if self.config.retrieval.strategy in {"vector", "hybrid"}
            else None
        )
        retriever = Retriever(chunks, embedder)
        retriever.prepare(self.config.retrieval.strategy)
        indexing_ms = (time.perf_counter() - index_started) * 1000

        reranker = (
            create_reranker(self.config.reranking.backend, self.config.reranking.model)
            if self.config.reranking.enabled
            else None
        )
        generator = self._generator()
        traces: list[dict] = []
        for idx, question in enumerate(questions, 1):
            started = time.perf_counter()
            candidate_k = self.config.retrieval.top_k
            if self.config.reranking.enabled:
                candidate_k *= self.config.reranking.candidate_multiplier
            retrieved = retriever.retrieve(
                question.question,
                strategy=self.config.retrieval.strategy,
                top_k=self.config.retrieval.top_k,
                threshold=self.config.retrieval.similarity_threshold,
                vector_weight=self.config.retrieval.vector_weight,
                bm25_weight=self.config.retrieval.bm25_weight,
                candidate_k=candidate_k,
            )
            pre_rerank = [self._serialize_result(r) for r in retrieved]
            if self.config.reranking.enabled:
                if reranker is None:
                    raise RuntimeError("reranking is enabled but no reranker is configured")
                retrieved = rerank(question.question, retrieved, reranker, self.config.retrieval.top_k)
            else:
                retrieved = retrieved[: self.config.retrieval.top_k]
                for rank, result in enumerate(retrieved, 1):
                    result.rank = rank

            generation = generator.generate(
                question.question,
                retrieved,
                temperature=self.config.generation.temperature,
                prompt_template=self.config.generation.prompt_template,
            )
            metrics = evaluate_question(
                question.question,
                generation.answer,
                question.reference_answer,
                retrieved,
                question.relevant_document_ids,
                self.config.retrieval.top_k,
            )
            latency_ms = (time.perf_counter() - started) * 1000
            metrics["latency_ms"] = latency_ms
            metrics["generation_latency_ms"] = generation.latency_ms
            traces.append(
                {
                    "question_id": question.id,
                    "query": question.question,
                    "expected_answer": question.reference_answer,
                    "pre_rerank": pre_rerank,
                    "retrieved": [self._serialize_result(r) for r in retrieved],
                    "final_context": "\n\n".join(f"[{i}] {r.chunk.text}" for i, r in enumerate(retrieved, 1)),
                    "answer": generation.answer,
                    "metrics": metrics,
                    "prompt_tokens": generation.prompt_tokens,
                    "completion_tokens": generation.completion_tokens,
                    "model": generation.model,
                    "latency_ms": latency_ms,
                }
            )
            if progress:
                progress(idx, len(questions))

        aggregate = self._aggregate(
            traces,
            indexing_ms,
            len(chunks),
            embedder.model_name if embedder is not None else None,
        )
        index_snapshot = [
            {"id": c.id, "document_id": c.document_id, "ordinal": c.ordinal, "text": c.text,
             "embedding": c.embedding, "start_char": c.start_char, "end_char": c.end_char}
            for c in chunks
        ]
        return {"config": self.config.model_dump(), "traces": traces, "aggregate": aggregate, "indexed_chunks": index_snapshot}

    def _generator(self):
        if self.config.generation.provider == "extractive":
            return ExtractiveGenerator()
        return OllamaGenerator(
            self.ollama_base_url,
            self.config.generation.model,
            timeout=self.request_timeout_seconds,
        )

    @staticmethod
    def _serialize_result(result):
        return {
            "chunk_id": result.chunk.id,
            "document_id": result.chunk.document_id,
            "document_name": result.chunk.document_name,
            "text": result.chunk.text,
            "rank": result.rank,
            "score": result.score,
            "vector_score": result.vector_score,
            "bm25_score": result.bm25_score,
            "rerank_score": result.rerank_score,
            "start_char": result.chunk.start_char,
            "end_char": result.chunk.end_char,
        }

    @staticmethod
    def _aggregate(
        traces: list[dict],
        indexing_ms: float,
        chunk_count: int,
        embedding_model: str | None,
    ) -> dict:
        metric_names = [
            "precision_at_k", "recall_at_k", "mrr", "hit_rate", "answer_similarity",
            "context_utilization_heuristic", "citation_coverage", "groundedness_heuristic",
            "answer_relevance_heuristic", "latency_ms", "generation_latency_ms",
        ]
        output: dict[str, float | int | str | None] = {
            "indexing_time_ms": indexing_ms,
            "chunk_count": chunk_count,
            "embedding_model_resolved": embedding_model,
            "question_count": len(traces),
        }
        for name in metric_names:
            values = [t["metrics"].get(name) for t in traces if t["metrics"].get(name) is not None]
            output[name] = statistics.fmean(values) if values else None
        prompt_tokens = [t["prompt_tokens"] for t in traces if t.get("prompt_tokens") is not None]
        completion_tokens = [t["completion_tokens"] for t in traces if t.get("completion_tokens") is not None]
        output["prompt_tokens_total"] = sum(prompt_tokens) if prompt_tokens else None
        output["completion_tokens_total"] = sum(completion_tokens) if completion_tokens else None
        return output
