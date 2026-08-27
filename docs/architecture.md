# Architecture

RAGBench separates experiment semantics from delivery concerns so retrieval behavior can be tested without depending on the web framework or database query planner.

```mermaid
flowchart LR
    UI[Next.js experiment UI] --> API[FastAPI]
    CLI[ragbench CLI] --> API
    API --> DB[(PostgreSQL + pgvector)]
    API --> FS[Validated document storage]
    API --> Q[(Queued runs)]
    Worker[Experiment worker] --> Q
    Worker --> Engine[Experiment engine]
    Engine --> Chunk[Chunking]
    Chunk --> Retrieve{Retrieval strategy}
    Retrieve -->|vector / hybrid| Embed[Embeddings]
    Retrieve -->|BM25 / hybrid| Sparse[BM25]
    Embed --> Rank[Candidate ranking]
    Sparse --> Rank
    Rank --> Rerank[Optional reranker]
    Rerank --> Gen[Generation]
    Gen --> Eval[Metrics + trace]
    Eval --> DB
```

## Design boundaries

### Experiment engine

`ragbench/core` is independent from FastAPI and SQLAlchemy. It accepts typed source documents, evaluation questions, and an immutable `ExperimentConfig`, then returns an index snapshot, per-question traces, and aggregate metrics. Unit tests can therefore exercise ranking and metric semantics without an HTTP server.

The engine only initializes components required by the selected experiment. A BM25-only run does not embed the corpus or queries, and a disabled reranker is not instantiated. Configured semantic backends fail explicitly when their dependencies/models are unavailable instead of silently switching to a different algorithm.

### Persistence

The database stores datasets, source documents, question labels, reusable configurations, immutable run snapshots, indexed chunks, generated answers, retrieval results, and metrics. PostgreSQL installations store chunk embeddings in a `vector` column. SQLite is a dependency-light development/test fallback where vectors are serialized as JSON; the PostgreSQL/pgvector Alembic migration is not intended for SQLite.

### Run execution

Local development defaults to `RAGBENCH_EXECUTION_MODE=inprocess`, which schedules the experiment with a FastAPI background task. Docker/production uses `worker` mode. Workers claim queued runs with `SELECT ... FOR UPDATE SKIP LOCKED` on PostgreSQL, so multiple workers can compete without normally executing the same run twice.

A short `claimed` state records the claim timestamp. Claims older than `RAGBENCH_WORKER_CLAIM_TIMEOUT_SECONDS` are eligible for recovery, preventing a worker crash between claim and execution from leaving a run permanently stuck. Progress is persisted after each evaluation question; terminal failures store a bounded error message and a `failed` status.

### Reproducibility

Every run stores the complete configuration snapshot: chunking, embedding, retrieval, reranking, generation, and prompt settings. Once a dataset has an experiment run, its documents and questions are locked. Deleting all runs for that dataset unlocks it. This prevents later corpus or label edits from changing the meaning of comparisons that appear to target the same dataset.

Documents and questions are ordered deterministically by creation timestamp and ID before execution, which keeps chunk/index and question processing order stable across database backends.

## Why both in-process retrieval and pgvector persistence?

The experiment engine scores the configured candidate corpus inside the worker process. That keeps BM25, exact dense similarity, hybrid normalization, and reranking on the same chunk set and avoids introducing database-specific ANN behavior as an uncontrolled experimental variable. The resulting embeddings are persisted to pgvector as an inspectable run snapshot.

RAGBench permits different embedding models per run, so vector dimensionality can vary. A global HNSW index would require a fixed dimension and would add approximation parameters to the benchmark. A future vector-store adapter can expose ANN behavior as explicit experiment configuration rather than hiding it.

## Failure model

A run can fail during parsing, model initialization, embedding, retrieval, reranking, or generation. The run boundary logs the server-side exception, stores a bounded user-visible error, and marks the run `failed`. Missing relevance labels do not create false zero scores: label-dependent retrieval metrics are stored as `null`.
