from ragbench.core.configuration import ExperimentConfig
from ragbench.core.experiment import ExperimentRunner
from ragbench.core.types import SourceDocument, EvalQuestion


def test_experiment_executes_end_to_end_offline():
    docs = [
        SourceDocument("d1", "dense.txt", "Dense retrieval represents text with embeddings. Cosine similarity ranks vector matches."),
        SourceDocument("d2", "hybrid.txt", "Hybrid retrieval combines BM25 lexical scoring with vector similarity to improve recall."),
    ]
    qs = [EvalQuestion("q1", "What does hybrid retrieval combine?", "BM25 and vector similarity", {"d2"})]
    cfg = ExperimentConfig.model_validate({
        "name": "test",
        "chunking": {"size": 120, "overlap": 20},
        "embedding": {"backend": "hashing", "model": "hashing"},
        "retrieval": {"strategy": "hybrid", "top_k": 2},
        "reranking": {"enabled": True, "backend": "lexical"},
        "generation": {"provider": "extractive", "model": "baseline", "temperature": 0},
    })
    result = ExperimentRunner(cfg).run(docs, qs)
    assert result["aggregate"]["question_count"] == 1
    assert result["aggregate"]["hit_rate"] == 1.0
    assert result["traces"][0]["answer"]
    assert result["traces"][0]["retrieved"][0]["document_id"] == "d2"


def test_configured_semantic_backend_does_not_silently_fallback(monkeypatch):
    import builtins
    import pytest
    from ragbench.core.embeddings import create_embedder

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "sentence_transformers":
            raise ImportError("blocked for test")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(RuntimeError, match="sentence-transformers is required"):
        create_embedder("sentence-transformers", "example/model")


def test_disabled_reranking_does_not_initialize_reranker(monkeypatch):
    import ragbench.core.experiment as module

    def should_not_run(*args, **kwargs):
        raise AssertionError("disabled reranking must not initialize a reranker")

    monkeypatch.setattr(module, "create_reranker", should_not_run)
    docs = [SourceDocument("d1", "doc.txt", "BM25 lexical retrieval ranks exact query terms.")]
    questions = [EvalQuestion("q1", "What does BM25 rank?", None, {"d1"})]
    cfg = ExperimentConfig.model_validate({
        "embedding": {"backend": "hashing", "model": "hashing"},
        "retrieval": {"strategy": "bm25", "top_k": 1},
        "reranking": {"enabled": False, "backend": "cross-encoder"},
        "generation": {"provider": "extractive", "model": "baseline", "temperature": 0},
    })
    result = ExperimentRunner(cfg).run(docs, questions)
    assert result["aggregate"]["hit_rate"] == 1.0


def test_bm25_experiment_does_not_initialize_embedder(monkeypatch):
    import ragbench.core.experiment as module

    def should_not_run(*args, **kwargs):
        raise AssertionError("BM25-only experiments must not initialize an embedder")

    monkeypatch.setattr(module, "create_embedder", should_not_run)
    docs = [SourceDocument("d1", "doc.txt", "BM25 ranks lexical term matches.")]
    questions = [EvalQuestion("q1", "What does BM25 rank?", None, {"d1"})]
    cfg = ExperimentConfig.model_validate(
        {
            "embedding": {"backend": "sentence-transformers", "model": "unused/model"},
            "retrieval": {"strategy": "bm25", "top_k": 1},
            "reranking": {"enabled": False, "backend": "cross-encoder"},
            "generation": {"provider": "extractive", "model": "baseline", "temperature": 0},
        }
    )

    result = ExperimentRunner(cfg).run(docs, questions)

    assert result["aggregate"]["embedding_model_resolved"] is None
    assert all(chunk["embedding"] is None for chunk in result["indexed_chunks"])
