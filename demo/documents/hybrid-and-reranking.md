# Hybrid Retrieval and Reranking

Hybrid retrieval combines dense vector similarity with sparse lexical retrieval such as BM25. The purpose is to capture semantic similarity while preserving strong exact-term matching. Score normalization or rank-fusion methods are needed because dense and sparse scores have different scales.

A reranker evaluates a smaller candidate set after initial retrieval. Cross-encoder rerankers jointly encode the query and candidate passage, usually producing better ordering than independent embeddings at a higher computational cost. A typical pipeline retrieves more candidates than the final top-k, reranks them, and only then builds the generation context.
