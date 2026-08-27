export type MetricMap = Record<string, number | string | null | undefined>;

export type Dataset = {
  id: string;
  name: string;
  description: string;
  document_count: number;
  question_count: number;
  locked: boolean;
};

export type DocumentRecord = {
  id: string;
  filename: string;
  size_bytes: number;
  created_at?: string;
};

export type QuestionRecord = {
  id: string;
  text: string;
  reference_answer?: string | null;
  relevant_document_ids: string[];
};

export type DatasetDetail = Dataset & {
  documents: DocumentRecord[];
  questions: QuestionRecord[];
};

export type ExperimentConfig = {
  name: string;
  chunking: { size: number; overlap: number };
  embedding: { model: string; backend: "sentence-transformers" | "hashing" };
  retrieval: {
    strategy: "vector" | "bm25" | "hybrid";
    top_k: number;
    similarity_threshold: number;
    vector_weight: number;
    bm25_weight: number;
  };
  reranking: {
    enabled: boolean;
    model: string;
    backend: "cross-encoder" | "lexical";
    candidate_multiplier: number;
  };
  generation: {
    provider: "ollama" | "extractive";
    model: string;
    temperature: number;
    prompt_template: string;
  };
};

export type ExperimentRun = {
  id: string;
  dataset_id: string;
  configuration_id?: string | null;
  name: string;
  status: "queued" | "claimed" | "running" | "completed" | "failed" | string;
  config: ExperimentConfig;
  aggregate_metrics?: MetricMap | null;
  error?: string | null;
  progress_current: number;
  progress_total: number;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
};

export type SavedConfiguration = {
  id: string;
  name: string;
  payload: ExperimentConfig;
  created_at: string;
};

export type RetrievalTrace = {
  chunk_id: string;
  document_id: string;
  document_name: string;
  text: string;
  rank: number;
  score: number;
  vector_score?: number | null;
  bm25_score?: number | null;
  rerank_score?: number | null;
  pre_rerank_rank?: number | null;
  start_char: number;
  end_char: number;
};

export type AnswerTrace = {
  id: string;
  question_id: string;
  query: string;
  answer: string;
  expected_answer?: string | null;
  final_context: string;
  metrics: MetricMap;
  latency_ms: number;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  model?: string | null;
  retrieved: RetrievalTrace[];
};

export type ExperimentRunDetail = ExperimentRun & { answers: AnswerTrace[] };
