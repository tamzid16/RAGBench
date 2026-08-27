# RAGBench — RAG Evaluation & Experimentation Laboratory

<p align="center">
  <strong>Open-source RAG evaluation lab for controlled retrieval experiments, trace inspection, and reproducible run comparison.</strong>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-009688?style=flat-square&logo=fastapi&logoColor=white" />
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-Experiment_UI-000000?style=flat-square&logo=nextdotjs&logoColor=white" />
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
  <img alt="Tests" src="https://img.shields.io/badge/tests-pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-6E7681?style=flat-square" />
</p>

I built **RAGBench** to make RAG tuning measurable instead of intuitive. It is not a chat-with-documents demo: the product is centered on controlled retrieval experiments, immutable configuration snapshots, labeled evaluation questions, trace inspection, metric comparison, and repeatable CLI/YAML workflows.

A single experiment can vary chunk size, overlap, embedding model, retrieval strategy, top-k, thresholds, reranking, prompt template, local LLM, and temperature. RAGBench then re-indexes the dataset, runs every evaluation question, persists the full trace, calculates transparent metrics, and makes completed runs directly comparable.

> The demo corpus is synthetic and included in the repository. Core functionality does not require a paid API.

## Product preview

<table>
<tr>
<td width="50%"><img src="docs/screenshots/overview.png" alt="RAGBench evaluation overview" /></td>
<td width="50%"><img src="docs/screenshots/experiment.png" alt="RAGBench experiment configuration" /></td>
</tr>
<tr>
<td align="center"><sub>Evaluation overview and recent run quality</sub></td>
<td align="center"><sub>Explicit RAG configuration variables</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/compare.png" alt="RAGBench experiment comparison" /></td>
<td><img src="docs/screenshots/trace.png" alt="RAGBench per-question trace" /></td>
</tr>
<tr>
<td align="center"><sub>Run-to-run metric and configuration comparison</sub></td>
<td align="center"><sub>Retrieved chunks, scores, reranking, context and answer trace</sub></td>
</tr>
</table>

## What RAGBench evaluates

### Retrieval

- dense vector retrieval
- BM25 lexical retrieval
- weighted hybrid retrieval
- configurable top-k and similarity threshold
- optional cross-encoder reranking
- pre-rerank vs final rank inspection
- Precision@K
- Recall@K
- Mean Reciprocal Rank
- Hit Rate

### Generation

- local Ollama generation
- configurable model and temperature
- prompt templates snapshotted with every run
- reference-answer token F1
- prompt/completion token counts when available
- generation and end-to-end latency

### RAG-level diagnostics

- context utilization **heuristic**
- groundedness **heuristic**
- answer relevance **heuristic**
- citation coverage
- indexing time
- question latency

Heuristic metrics are deliberately named as heuristics in the API, database, UI, and documentation. They are useful diagnostics, not substitutes for human or semantic evaluation.

## Architecture

```mermaid
flowchart LR
    UI[Next.js UI] --> API[FastAPI]
    CLI[ragbench CLI] --> API
    API --> DB[(PostgreSQL + pgvector)]
    API --> Q[Queued experiment runs]
    Worker[Experiment worker] --> Q
    Worker --> Engine[Experiment engine]

    Engine --> Chunk[Chunking]
    Chunk --> Embed[Embeddings]
    Embed --> Retrieve{Retrieval}
    Retrieve -->|dense| Vector[Vector similarity]
    Retrieve -->|sparse| BM25[BM25]
    Retrieve -->|hybrid| Hybrid[Weighted fusion]
    Vector --> Rerank
    BM25 --> Rerank
    Hybrid --> Rerank[Optional cross-encoder reranker]
    Rerank --> LLM[Ollama / extractive baseline]
    LLM --> Metrics[Evaluation metrics]
    Metrics --> DB
```

The experiment engine lives independently from FastAPI/SQLAlchemy so ranking and metric behavior can be tested without the web stack. Docker uses a separate PostgreSQL-backed worker; local development can run experiments in-process for a simpler setup.

[Architecture details →](docs/architecture.md)

## Experiment lifecycle

```mermaid
flowchart TD
    A[Create dataset] --> B[Upload documents]
    B --> C[Add evaluation questions]
    C --> D[Optional references + relevance labels]
    D --> E[Configure experiment]
    E --> F[Snapshot config + lock dataset]
    F --> G[Chunk + prepare configured index]
    G --> H[Retrieve candidates]
    H --> I[Optional reranking]
    I --> J[Build final context]
    J --> K[Generate answer]
    K --> L[Calculate metrics]
    L --> M[Persist full trace]
    M --> N[Compare runs]
```

Each completed question trace contains:

- query
- retrieved chunks
- dense and BM25 scores
- pre-rerank and final rank
- reranker score
- final generation context
- generated answer
- expected answer, if supplied
- retrieval/generation metrics
- prompt/completion token counts, when available
- wall-clock latency

## Experiment variables

| Layer | Parameters |
|---|---|
| Chunking | size, overlap |
| Embeddings | backend, model |
| Retrieval | vector / BM25 / hybrid, top-k, threshold, vector weight, BM25 weight |
| Reranking | enabled, backend, cross-encoder model, candidate multiplier |
| Generation | provider, model, temperature, prompt template |

A run always stores its entire configuration snapshot. Once a dataset has a run, RAGBench also locks its documents and evaluation questions; deleting all runs for that dataset unlocks it. This prevents comparisons that silently reuse a dataset name after changing the corpus or labels.

## Example comparison

| | Experiment A | Experiment B |
|---|---:|---:|
| Chunk size | 500 | 1000 |
| Top K | 5 | 3 |
| Retrieval | Hybrid | Vector |
| Reranker | On | Off |
| Hit Rate | measured | measured |
| MRR | measured | measured |
| Answer similarity | measured when references exist | measured when references exist |
| Latency | measured | measured |
| Indexing time | measured | measured |

RAGBench intentionally does **not** collapse these dimensions into one opaque “RAG score.” A pipeline with higher recall and slower latency may be a better or worse choice depending on the application.

## Retrieval implementation

### Dense retrieval

The default embedding backend uses `sentence-transformers/all-MiniLM-L6-v2`. Embeddings are normalized and scored with cosine similarity.

A deterministic hashing embedder is included only for offline tests and dependency-light demos. It makes the full experiment engine testable without downloading model weights; it is not presented as a semantic embedding replacement.

### BM25

BM25 is implemented directly in the repository rather than hidden behind a library wrapper. The implementation includes term frequency, inverse document frequency, document-length normalization, `k1`, and `b`.

### Hybrid retrieval

Dense and BM25 scores are min-max normalized independently, then combined using persisted vector/BM25 weights. The trace retains the component scores so hybrid behavior is inspectable.

### Reranking

The default reranker is the free cross-encoder `cross-encoder/ms-marco-MiniLM-L-6-v2`. The initial retriever fetches more than final top-k, the cross-encoder reorders that candidate pool, and only the final top-k becomes generation context.

[Retrieval design →](docs/retrieval.md)

## Metrics

| Metric | Type | Ground truth required? |
|---|---|---:|
| Precision@K | retrieval | yes |
| Recall@K | retrieval | yes |
| MRR | retrieval | yes |
| Hit Rate | retrieval | yes |
| Answer similarity | reference answer | yes |
| Context utilization | heuristic | no |
| Groundedness | heuristic | no |
| Answer relevance | heuristic | no |
| Citation coverage | structural | no |
| Indexing time | operational | no |
| Question latency | operational | no |
| Token counts | operational | provider-dependent |

If relevance labels are missing, retrieval metrics are `null` rather than falsely reported as zero.

[Metric definitions and limitations →](docs/metrics.md)

## Tech stack

**AI / retrieval**

- Python
- sentence-transformers
- cross-encoder reranking
- custom BM25 implementation
- Ollama
- explicit extractive generation baseline for offline tests/demo

**Backend / data**

- FastAPI
- Pydantic
- SQLAlchemy
- PostgreSQL
- pgvector
- Alembic
- PostgreSQL-backed experiment worker

**Frontend**

- Next.js
- TypeScript
- lightweight custom visualization components
- responsive dark developer-tool UI

**Engineering**

- Typer CLI
- YAML experiment configuration
- pytest
- Ruff
- Docker Compose
- GitHub Actions

## Quick start with Docker

### 1. Clone and configure

```bash
git clone <your-repository-url>
cd ragbench
cp .env.example .env
```

### 2. Start PostgreSQL, API, worker, and web UI

```bash
docker compose up --build
```

Open:

- UI: `http://localhost:3000`
- API: `http://localhost:8000`
- OpenAPI: `http://localhost:8000/docs`

### 3. Start Ollama locally

Install Ollama separately, then pull the default demo model:

```bash
ollama pull qwen2.5:7b
ollama serve
```

Docker points the API/worker to the host Ollama instance through `host.docker.internal`.

## Local development

### Backend

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
```

For PostgreSQL + pgvector, point `RAGBENCH_DATABASE_URL` at PostgreSQL, then run migrations and the API:

```bash
alembic upgrade head
uvicorn ragbench.main:app --reload
```

For a dependency-light SQLite development loop:

```bash
export RAGBENCH_DATABASE_URL=sqlite:///./ragbench.db
export RAGBENCH_EXECUTION_MODE=inprocess
uvicorn ragbench.main:app --reload
```

The FastAPI lifespan creates SQLite tables automatically in development/test mode. **Do not run the PostgreSQL/pgvector Alembic migration against SQLite.** Docker is the recommended path when validating production database behavior.

### Key environment variables

| Variable | Purpose |
|---|---|
| `RAGBENCH_DATABASE_URL` | SQLite or PostgreSQL connection URL |
| `RAGBENCH_EXECUTION_MODE` | `inprocess` for local development or `worker` for queued execution |
| `RAGBENCH_OLLAMA_BASE_URL` | generation endpoint used by the backend/worker |
| `RAGBENCH_MAX_UPLOAD_MB` | per-document upload limit |
| `RAGBENCH_MAX_BATCH_UPLOAD_MB` | total upload request limit |
| `RAGBENCH_WORKER_CLAIM_TIMEOUT_SECONDS` | stale pre-execution claim recovery window |
| `NEXT_PUBLIC_API_URL` | browser-visible FastAPI base URL |

See [`.env.example`](.env.example) for the complete local/Docker configuration.

### Frontend

```bash
cd apps/web
npm install
npm run dev
```

### Seed the synthetic demo dataset

From the repository root:

```bash
PYTHONPATH=apps/api python scripts/seed_demo.py
```

The generated demo corpus covers chunking, dense retrieval, BM25, hybrid retrieval, reranking, and RAG metrics.

## CLI

Installing the backend package exposes a `ragbench` command.

### Ingest a directory

```bash
ragbench ingest ./documents --dataset "Internal docs"
```

### Validate YAML

```bash
ragbench validate-config demo/experiment-local.yaml
```

### Run an experiment

```bash
ragbench run demo/experiment-local.yaml --dataset-id <dataset_uuid>
```

The CLI waits up to one hour by default; `--wait-timeout-seconds` changes that bound, and `--no-wait` returns immediately after queueing. You can alternatively put `dataset_id` at the top level of the YAML file.

### Compare runs

```bash
ragbench compare <run_001_uuid> <run_002_uuid>
```

The CLI prints retrieval strategy, top-k, Hit Rate, MRR, answer score, latency, and indexing time side by side.

## YAML experiment configuration

```yaml
name: Hybrid 600 / top-5

chunking:
  size: 600
  overlap: 100

embedding:
  backend: sentence-transformers
  model: sentence-transformers/all-MiniLM-L6-v2

retrieval:
  strategy: hybrid
  top_k: 5
  similarity_threshold: 0.0
  vector_weight: 0.6
  bm25_weight: 0.4

reranking:
  enabled: true
  backend: cross-encoder
  model: cross-encoder/ms-marco-MiniLM-L-6-v2
  candidate_multiplier: 3

generation:
  provider: ollama
  model: qwen2.5:7b
  temperature: 0.1
```

Two ready-to-run configurations are included:

- `demo/experiment-local.yaml` — sentence-transformers + cross-encoder + Ollama
- `demo/experiment-offline.yaml` — dependency-light deterministic baseline

[Experiment methodology →](docs/experiments.md)

## Question import/export

Datasets can import evaluation questions as JSON or CSV and export them in the same formats.

```json
{
  "questions": [
    {
      "question": "Why use hybrid retrieval?",
      "reference_answer": "To combine semantic and lexical matching.",
      "relevant_document_ids": ["document-uuid"]
    }
  ]
}
```

Document-level relevance labels enable Precision@K, Recall@K, MRR, and Hit Rate. Reference answers enable the deterministic answer-similarity baseline.

> **Dataset lock:** after the first experiment is created, documents, questions, and relevance labels are read-only until all runs for that dataset are deleted. This keeps run comparisons tied to the same evaluation corpus.

## API overview

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/dashboard` | experiment/dataset summary |
| `GET/POST/DELETE` | `/api/datasets...` | manage datasets and their locked lifecycle |
| `POST/DELETE` | `/api/datasets/{id}/documents...` | upload or remove source documents |
| `POST/DELETE` | `/api/datasets/{id}/questions...` | manage evaluation questions and labels |
| `POST` | `/api/datasets/{id}/questions/import-file` | import JSON/CSV questions |
| `GET` | `/api/datasets/{id}/questions/export` | export JSON/CSV questions |
| `GET/POST/DELETE` | `/api/configurations...` | manage reusable experiment configurations |
| `POST` | `/api/experiments` | queue an immutable experiment snapshot |
| `GET` | `/api/experiments` | list runs |
| `GET/DELETE` | `/api/experiments/{id}` | inspect or remove a run |
| `POST` | `/api/experiments/compare` | compare completed runs from one dataset |

FastAPI also exposes the full interactive OpenAPI schema at `/docs`.

## Database model

```mermaid
erDiagram
    DATASETS ||--o{ DOCUMENTS : contains
    DATASETS ||--o{ QUESTIONS : evaluates
    DATASETS ||--o{ EXPERIMENT_RUNS : runs
    CONFIGURATIONS ||--o{ EXPERIMENT_RUNS : snapshots
    EXPERIMENT_RUNS ||--o{ INDEXED_CHUNKS : indexes
    EXPERIMENT_RUNS ||--o{ GENERATED_ANSWERS : produces
    QUESTIONS ||--o{ GENERATED_ANSWERS : answers
    GENERATED_ANSWERS ||--o{ RETRIEVAL_RESULTS : cites
```

On PostgreSQL, `indexed_chunks.embedding` is a real pgvector column. The experiment engine also preserves its in-process index snapshot to keep BM25/dense/hybrid scoring deterministic across the same candidate corpus.

## Testing

```bash
make test
```

The backend suite currently contains **32 tests** covering:

- chunking, BM25, vector and hybrid ranking
- explicit embedding/reranker backend behavior (no silent algorithm substitution)
- retrieval and heuristic metric semantics
- strict YAML/configuration validation
- end-to-end offline experiment execution
- dataset immutability and relevance-label integrity
- document type/signature validation, full-text binary rejection, and import/export
- cross-dataset comparison rejection
- full dashboard run counting
- worker queue claiming and stale-claim recovery

CI additionally runs Ruff and coverage, executes an Alembic `upgrade → downgrade → upgrade` smoke test against a real pgvector PostgreSQL service, then runs frontend linting, TypeScript typechecking, and the production Next.js build.

## Project structure

```text
ragbench/
├── apps/
│   ├── api/
│   │   ├── ragbench/
│   │   │   ├── api/
│   │   │   ├── core/
│   │   │   ├── db/
│   │   │   ├── services/
│   │   │   ├── cli.py
│   │   │   ├── main.py
│   │   │   └── worker.py
│   │   ├── alembic/
│   │   └── tests/
│   └── web/
│       ├── app/
│       ├── components/
│       ├── lib.ts
│       └── types.ts
├── demo/
│   ├── documents/
│   ├── questions.json
│   └── experiment-*.yaml
├── docs/
│   ├── architecture.md
│   ├── experiments.md
│   ├── metrics.md
│   ├── retrieval.md
│   └── screenshots/
├── scripts/
├── SECURITY.md
├── docker-compose.yml
└── README.md
```

## Security model

RAGBench treats uploaded files strictly as data and never executes document contents. Upload type/size and filenames are validated server-side. The current project is intentionally a self-hosted/single-user lab and does not ship multi-user authentication; see [SECURITY.md](SECURITY.md) before exposing it beyond a trusted environment.

## Limitations

- Chunk sizes are character-based rather than tokenizer-aware.
- Current relevance labels are document-level, not chunk-level.
- The answer-similarity baseline is lexical token F1 and under-rewards valid paraphrases.
- Groundedness, context utilization, and answer relevance are lexical heuristics, not semantic judges.
- The worker model is intentionally simple and PostgreSQL-backed; very large benchmark fleets would benefit from a dedicated distributed queue.
- The in-process dense index is designed for controlled lab-scale experiments, not billion-vector retrieval.
- Local model latency varies substantially by model size and hardware.

## Roadmap

- [ ] chunk-level relevance judgments
- [ ] reciprocal-rank-fusion hybrid strategy
- [ ] token-aware and semantic chunkers
- [ ] nDCG@K and MAP
- [ ] bootstrap confidence intervals
- [ ] repeated-run variance analysis
- [ ] parameter sweep runner
- [ ] experiment tags and notes
- [ ] dataset version hashes
- [ ] semantic evaluation with optional local judge models
- [ ] exportable HTML/Markdown benchmark reports
- [ ] pluggable remote vector-store adapters

## Why I built it

Most small RAG projects prove that retrieval can be connected to an LLM. RAGBench is meant to show the harder engineering work: understanding *why* one RAG configuration performs differently from another, recording enough evidence to reproduce the result, and treating retrieval as a measurable system rather than an implementation detail.

The project deliberately exposes BM25, dense scoring, hybrid fusion, reranking, evaluation labels, heuristic caveats, latency, token accounting, and question-level traces so pipeline trade-offs are visible instead of hidden behind a chat interface.

## License

MIT — see [LICENSE](LICENSE).
