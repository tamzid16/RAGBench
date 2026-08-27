# Metrics

RAGBench separates **retrieval metrics**, **reference-answer metrics**, **heuristic diagnostics**, and **operational metrics**. This matters because the metrics do not have the same evidentiary strength.

## Retrieval metrics

These metrics require ground-truth relevance labels. In RAGBench the label is a set of relevant **document IDs** for each evaluation question. If no labels exist, the metric is stored as `null` rather than zero.

### Precision@K

\[
Precision@K = \frac{\text{relevant results in top K}}{K}
\]

Useful when irrelevant context is costly. It penalizes a top-k list that includes many non-relevant documents.

### Recall@K

\[
Recall@K = \frac{\text{relevant items recovered in top K}}{\text{all labeled relevant items}}
\]

Useful when missing evidence is the main failure mode.

### Reciprocal Rank / MRR

For one question, reciprocal rank is `1 / rank` of the first relevant result. RAGBench reports the mean across labeled questions. It rewards systems that surface at least one useful result early.

### Hit Rate

Binary per question: `1` if at least one labeled relevant document appears in top-k, otherwise `0`. Aggregate hit rate is the mean across labeled questions.

## Reference-answer metric

### Answer similarity

RAGBench uses token-level F1 against a supplied reference answer. It is transparent, deterministic, and free, but it under-rewards valid paraphrases and can over-reward answers that copy reference vocabulary without preserving meaning.

It should be treated as a baseline lexical answer score rather than a semantic correctness metric.

## Heuristic diagnostics

The UI and API deliberately retain the `_heuristic` suffix for these metrics.

### Context utilization heuristic

Fraction of unique answer tokens that also appear in retrieved context. High values indicate that the answer vocabulary is strongly tied to retrieved evidence; they do not prove factual support.

### Groundedness heuristic

The answer is split into sentences. For each sentence, RAGBench measures lexical overlap of content tokens with the full retrieved context. The metric is the fraction of sentences crossing a support threshold.

**Limitation:** paraphrases may look unsupported, while copied-but-misleading text may look highly grounded.

### Answer relevance heuristic

Fraction of question tokens also found in the answer. It detects some off-topic generations but is not a semantic relevance model.

### Citation coverage

Counts valid bracket references such as `[1]` and `[2]` relative to the number of retrieved context blocks. This measures citation presence/coverage, not citation correctness.

## Operational metrics

### Indexing time

Wall-clock duration to chunk and embed all source documents for a run.

### Question latency

Wall-clock time covering retrieval, optional reranking, generation, and metric calculation for one question.

### Generation latency

Provider-reported wall-clock duration around the model generation request.

### Token counts

Prompt and completion token counts are recorded when the generation provider reports them. The explicit extractive baseline estimates tokens using whitespace-delimited words and should not be compared directly with tokenizer-native counts.

## Interpreting comparisons

A better retrieval score with worse latency can still be the right trade-off. RAGBench therefore does not produce a single synthetic “RAG score.” Compare multiple dimensions, use confidence intervals/repeated runs for stochastic generators, and inspect traces before attributing a metric change to a specific pipeline component.
