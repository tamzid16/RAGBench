from ragbench.core.reranking import LexicalReranker, rerank
from ragbench.core.types import Chunk, RetrievedChunk


def test_lexical_reranker_changes_order():
    a = RetrievedChunk(Chunk("a", "d1", "a", "unrelated material", 0, 10, 0), score=0.9)
    b = RetrievedChunk(Chunk("b", "d2", "b", "hybrid retrieval combines bm25 vector", 0, 10, 0), score=0.4)
    ranked = rerank("hybrid retrieval bm25", [a, b], LexicalReranker(), 2)
    assert ranked[0].chunk.id == "b"
    assert ranked[0].rerank_score > ranked[1].rerank_score


def test_cross_encoder_backend_does_not_silently_fallback(monkeypatch):
    import builtins
    import pytest
    from ragbench.core.reranking import create_reranker

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "sentence_transformers":
            raise ImportError("blocked for test")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(RuntimeError, match="cross-encoder"):
        create_reranker("cross-encoder", "example/model")
