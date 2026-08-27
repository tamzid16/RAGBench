import pytest
from pydantic import ValidationError
from ragbench.core.configuration import ExperimentConfig


def test_yaml_configuration_parses():
    cfg = ExperimentConfig.from_yaml("""
name: Hybrid 600
chunking:
  size: 600
  overlap: 100
retrieval:
  strategy: hybrid
  top_k: 5
reranking:
  enabled: true
  backend: lexical
generation:
  provider: extractive
  model: baseline
  temperature: 0
""")
    assert cfg.chunking.size == 600
    assert cfg.retrieval.strategy == "hybrid"
    assert cfg.reranking.enabled is True


def test_invalid_overlap_rejected():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate({"chunking": {"size": 500, "overlap": 500}})


def test_prompt_requires_context_and_question():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate({"generation": {"prompt_template": "answer this"}})


def test_invalid_execution_style_values_are_rejected_by_settings(monkeypatch):
    from ragbench.config import Settings
    monkeypatch.setenv("RAGBENCH_EXECUTION_MODE", "magic")
    with pytest.raises(ValidationError):
        Settings()


def test_unknown_configuration_fields_are_rejected():
    with pytest.raises(ValidationError):
        ExperimentConfig.model_validate({"retrieval": {"topk": 5}})


def test_yaml_allows_cli_dataset_id_but_does_not_persist_it():
    cfg = ExperimentConfig.from_yaml("dataset_id: abc\nretrieval:\n  strategy: bm25\n")
    assert cfg.retrieval.strategy == "bm25"
    assert "dataset_id" not in cfg.model_dump()
