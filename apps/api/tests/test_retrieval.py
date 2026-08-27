from ragbench.core.embeddings import HashingEmbedder
from ragbench.core.retrieval import Retriever
from ragbench.core.types import Chunk


def chunks():
    texts = [
        "Dense vector retrieval uses embeddings and cosine similarity.",
        "BM25 is a sparse lexical retrieval algorithm based on term statistics.",
        "Hybrid retrieval fuses vector similarity with lexical BM25 scores.",
    ]
    return [Chunk(str(i), f"d{i}", f"doc{i}.txt", t, 0, len(t), 0) for i, t in enumerate(texts)]


def test_vector_retrieval_returns_ranked_results():
    results = Retriever(chunks(), HashingEmbedder()).retrieve("embedding vector similarity", "vector", top_k=2)
    assert len(results) == 2
    assert results[0].rank == 1
    assert results[0].score >= results[1].score


def test_hybrid_retrieval_uses_both_signals():
    results = Retriever(chunks(), HashingEmbedder()).retrieve("hybrid bm25 vector", "hybrid", top_k=3)
    assert results[0].chunk.document_id == "d2"
    assert results[0].bm25_score is not None
    assert results[0].vector_score is not None


def test_bm25_does_not_call_embedding_backend():
    class FailingEmbedder:
        model_name = "should-not-run"
        def encode(self, texts):
            raise AssertionError("BM25-only retrieval must not embed")

    retriever = Retriever(chunks(), FailingEmbedder())
    retriever.prepare("bm25")
    results = retriever.retrieve("bm25 lexical", "bm25", top_k=2)
    assert results
    assert results[0].vector_score is None
    assert results[0].bm25_score is not None
