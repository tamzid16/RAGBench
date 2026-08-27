from ragbench.core.metrics import precision_at_k, recall_at_k, reciprocal_rank, hit_rate, token_f1, groundedness_heuristic, citation_coverage
from ragbench.core.types import Chunk, RetrievedChunk


def result(doc, rank):
    return RetrievedChunk(Chunk(doc, doc, doc, "retrieval evidence about vector search", 0, 20, 0), score=1.0, rank=rank)


def test_retrieval_metrics_with_labels():
    results = [result("d1", 1), result("d2", 2), result("d3", 3)]
    relevant = {"d2", "d4"}
    assert precision_at_k(results, relevant, 2) == 0.5
    assert recall_at_k(results, relevant, 2) == 0.5
    assert reciprocal_rank(results, relevant) == 0.5
    assert hit_rate(results, relevant, 2) == 1.0


def test_retrieval_metrics_without_labels_are_unknown():
    assert precision_at_k([], set(), 5) is None
    assert recall_at_k([], set(), 5) is None


def test_generation_metrics_are_bounded():
    assert token_f1("vector retrieval", "vector retrieval system") > 0
    assert 0 <= groundedness_heuristic("Vector search uses embeddings.", "Embeddings power vector search.") <= 1
    assert citation_coverage("Evidence [1] and [2].", 2) == 1.0
