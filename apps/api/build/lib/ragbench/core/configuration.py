from __future__ import annotations

from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChunkingConfig(StrictConfigModel):
    size: int = Field(default=600, ge=100, le=4000)
    overlap: int = Field(default=100, ge=0, le=1500)

    @model_validator(mode="after")
    def validate_overlap(self):
        if self.overlap >= self.size:
            raise ValueError("chunk overlap must be smaller than chunk size")
        return self


class EmbeddingConfig(StrictConfigModel):
    model: str = Field(default="sentence-transformers/all-MiniLM-L6-v2", min_length=1, max_length=300)
    backend: Literal["sentence-transformers", "hashing"] = "sentence-transformers"


class RetrievalConfig(StrictConfigModel):
    strategy: Literal["vector", "bm25", "hybrid"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=50)
    similarity_threshold: float = Field(default=0.0, ge=0.0, le=1.0)
    vector_weight: float = Field(default=0.6, ge=0.0, le=1.0)
    bm25_weight: float = Field(default=0.4, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_weights(self):
        if self.strategy == "hybrid" and (self.vector_weight + self.bm25_weight) <= 0:
            raise ValueError("hybrid retrieval requires a positive retrieval weight")
        return self


class RerankingConfig(StrictConfigModel):
    enabled: bool = True
    model: str = Field(default="cross-encoder/ms-marco-MiniLM-L-6-v2", min_length=1, max_length=300)
    backend: Literal["cross-encoder", "lexical"] = "cross-encoder"
    candidate_multiplier: int = Field(default=3, ge=1, le=10)


class GenerationConfig(StrictConfigModel):
    provider: Literal["ollama", "extractive"] = "ollama"
    model: str = Field(default="qwen2.5:7b", min_length=1, max_length=300)
    temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    prompt_template: str = Field(
        default=(
            "Answer the question using only the supplied context. Cite evidence as [1], [2], etc.\n\n"
            "Question: {question}\n\nContext:\n{context}\n\nAnswer:"
        ),
        min_length=1,
        max_length=20_000,
    )

    @model_validator(mode="after")
    def validate_template(self):
        if "{question}" not in self.prompt_template or "{context}" not in self.prompt_template:
            raise ValueError("prompt_template must contain {question} and {context}")
        return self


class ExperimentConfig(StrictConfigModel):
    name: str = Field(default="Baseline hybrid experiment", min_length=1, max_length=120)
    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)
    embedding: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    reranking: RerankingConfig = Field(default_factory=RerankingConfig)
    generation: GenerationConfig = Field(default_factory=GenerationConfig)

    @classmethod
    def from_yaml(cls, text: str) -> "ExperimentConfig":
        data = yaml.safe_load(text) or {}
        if not isinstance(data, dict):
            raise ValueError("experiment YAML must contain a mapping/object")
        data = dict(data)
        data.pop("dataset_id", None)  # CLI convenience; not part of the persisted pipeline config.
        return cls.model_validate(data)

    def to_yaml(self) -> str:
        return yaml.safe_dump(self.model_dump(), sort_keys=False)
