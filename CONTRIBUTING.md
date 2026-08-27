# Contributing to RAGBench

RAGBench is an evaluation laboratory, so changes should preserve reproducibility and metric semantics.

1. Create a focused branch.
2. Add or update tests for retrieval, metrics, configuration, or API behavior.
3. Keep heuristic metrics explicitly labeled as heuristics.
4. Do not silently change the meaning of an existing metric; document semantic changes in `docs/metrics.md`.
5. Run `make test` and the frontend typecheck before opening a pull request.

For new retrieval/reranking backends, implement a small interface and keep configuration serializable so experiment snapshots remain reproducible.
