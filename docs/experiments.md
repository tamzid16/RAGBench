# Experiments

## Experiment lifecycle

1. Create or reuse a dataset.
2. Upload source documents.
3. Add evaluation questions.
4. Optionally attach reference answers and relevant-document labels.
5. Save or submit an experiment configuration.
6. RAGBench snapshots the configuration.
7. The worker re-chunks the dataset and embeds it only for vector/hybrid retrieval.
8. Every question runs through retrieval → optional reranking → generation → metrics.
9. Traces and aggregate metrics are persisted.
10. Compare completed runs in the UI or CLI.

## YAML configuration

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
  prompt_template: |
    Answer the question using only the supplied context.
    Cite evidence as [1], [2], etc.

    Question: {question}
    Context:
    {context}
    Answer:
```

## Controlled comparisons

For interpretable experiments, change one variable at a time:

- A: hybrid, top-k 5, reranker on
- B: hybrid, top-k 5, reranker off

The outcome difference can then be reasonably attributed to reranking, subject to generation stochasticity.

Multi-variable runs are still useful for broad search, but they do not isolate causal effects.

## Question imports

The API accepts JSON or CSV. JSON can be a raw array or `{ "questions": [...] }`.

```json
{
  "question": "Why use hybrid retrieval?",
  "reference_answer": "To combine semantic and lexical matching.",
  "relevant_document_ids": ["document-uuid"]
}
```

CSV columns:

```text
question,reference_answer,relevant_document_ids
Why use hybrid retrieval?,To combine semantic and lexical matching.,"[\"document-uuid\"]"
```

The same fields are exported by the dataset export endpoint.

## Reproducibility notes

The run snapshot records configuration, but model-server state can still introduce variability. For stronger reproducibility:

- pin exact local model versions
- set temperature to zero when supported
- record application and model-server versions
- run stochastic configurations multiple times
- rely on the enforced dataset lock: once a run exists, documents/questions cannot change until all runs for that dataset are deleted


## Dataset locking

Creating the first run for a dataset locks its documents, questions, reference answers, and relevance labels. This is enforced by the API and surfaced in the UI. Delete all runs for that dataset to unlock it, or create a new dataset when intentionally changing the evaluation corpus.
