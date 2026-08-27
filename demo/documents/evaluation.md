# RAG Evaluation

Retrieval evaluation asks whether relevant evidence was found and where it appeared in the ranking. Precision at K measures the fraction of the first K results that are relevant. Recall at K measures the fraction of known relevant items recovered in the first K results. Mean reciprocal rank rewards systems that place the first relevant result near the top. Hit rate records whether at least one relevant item appeared in the retrieval set.

Generation evaluation is harder without a trusted evaluator. Reference-answer overlap can provide a transparent signal but does not capture all valid paraphrases. Groundedness and context-utilization heuristics based on lexical overlap are useful diagnostics, but they are not semantic correctness guarantees. Evaluation reports should label such scores as heuristics.

Latency and token counts are operational metrics. Indexing time matters when chunking or embedding configurations are changed frequently, while per-question latency measures the user-facing cost of retrieval, reranking, and generation.
