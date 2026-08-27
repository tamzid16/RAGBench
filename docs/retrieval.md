# Retrieval

RAGBench exposes retrieval as an experiment variable rather than hiding it behind a single vector database call.

## Vector retrieval

Documents are chunked first, then embedded only when the selected strategy requires vector scoring. BM25-only runs do not initialize or call the embedding backend. The default embedding model is `sentence-transformers/all-MiniLM-L6-v2`. Query and chunk vectors are normalized and scored with cosine similarity.

For dependency-light tests and CI debugging, `backend: hashing` enables a deterministic hashing vectorizer. It is not intended as a semantic retrieval replacement; it exists so ranking behavior and experiment orchestration can be tested without downloading model weights.

## BM25

RAGBench implements BM25 directly in `core/bm25.py`. The implementation tracks:

- tokenized document lengths
- average document length
- per-document term frequency
- document frequency / inverse document frequency
- configurable `k1` and `b`

Keeping this code in-repository makes sparse-ranking behavior inspectable and removes a black-box dependency from the evaluation layer.

## Hybrid retrieval

Raw dense and BM25 scores have different scales. RAGBench min-max normalizes both score lists within the candidate corpus, then computes a weighted combination:

\[
score = \frac{w_v \cdot dense + w_b \cdot bm25}{w_v + w_b}
\]

The vector and BM25 weights are persisted in the run configuration.

This is intentionally simple and transparent. Reciprocal Rank Fusion is a reasonable future alternative when score distributions are unstable.

## Similarity threshold

The configured threshold is applied to the final retrieval score before candidate truncation. Thresholding can increase precision but creates a real risk of empty/insufficient context. Run comparisons should inspect both retrieval metrics and the number of retrieved chunks.

## Reranking

When reranking is enabled, the initial retriever asks for `top_k × candidate_multiplier` candidates. The default cross-encoder is `cross-encoder/ms-marco-MiniLM-L-6-v2`.

The cross-encoder jointly scores `(query, passage)` pairs, then only the final top-k candidates are sent to generation. RAGBench stores both the pre-rerank order and the final reranked order so the trace view can show what changed.

The `lexical` reranker is an explicit deterministic baseline for offline tests; it is never substituted silently for a configured cross-encoder.

## Chunking

The chunker prefers paragraph boundaries near the requested chunk size. If no suitable paragraph boundary exists, it falls back to whitespace. Overlap is applied after the chosen boundary.

Chunk size is measured in characters, not model tokens. This keeps the implementation model-independent, but token-aware chunking is a documented future improvement.
