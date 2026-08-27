from ragbench.core.bm25 import BM25Index


def test_bm25_prefers_matching_document():
    index = BM25Index(["vector databases store embeddings", "gardening tomatoes and basil", "hybrid retrieval combines bm25 and vectors"])
    scores = index.scores("bm25 hybrid retrieval")
    assert scores[2] > scores[0]
    assert scores[2] > scores[1]
