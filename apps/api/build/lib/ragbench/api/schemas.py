from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ragbench.core.configuration import ExperimentConfig


class APIModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class DatasetCreate(APIModel):
    name: str = Field(min_length=1, max_length=140)
    description: str = Field(default="", max_length=2000)


class QuestionCreate(APIModel):
    text: str = Field(min_length=2, max_length=4000)
    reference_answer: str | None = Field(default=None, max_length=12000)
    relevant_document_ids: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("relevant_document_ids")
    @classmethod
    def unique_document_ids(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("relevant_document_ids must not contain duplicates")
        return values


class QuestionImport(BaseModel):
    questions: list[QuestionCreate] = Field(min_length=1, max_length=1000)


class ConfigCreate(BaseModel):
    config: ExperimentConfig


class RunCreate(APIModel):
    dataset_id: str = Field(min_length=1, max_length=36)
    configuration_id: str | None = Field(default=None, max_length=36)
    config: ExperimentConfig | None = None
    name: str | None = Field(default=None, min_length=1, max_length=180)


class CompareRequest(BaseModel):
    run_ids: list[str] = Field(min_length=2, max_length=8)

    @field_validator("run_ids")
    @classmethod
    def unique_run_ids(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("run_ids must be unique")
        return values
