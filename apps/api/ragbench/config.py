from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RAGBench API"
    environment: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api"
    database_url: str = "sqlite:///./ragbench.db"
    cors_origins: list[str] = ["http://localhost:3000"]
    upload_dir: Path = Path("./data/uploads")
    max_upload_mb: int = Field(default=25, ge=1, le=250)
    max_batch_upload_mb: int = Field(default=100, ge=1, le=1000)
    max_extracted_chars: int = Field(default=5_000_000, ge=10_000, le=50_000_000)
    ollama_base_url: str = "http://localhost:11434"
    request_timeout_seconds: float = Field(default=90.0, ge=1.0, le=600.0)
    execution_mode: Literal["inprocess", "worker"] = "inprocess"
    worker_poll_seconds: float = Field(default=1.0, ge=0.1, le=60.0)
    worker_claim_timeout_seconds: int = Field(default=900, ge=30, le=86400)
    model_config = SettingsConfigDict(env_file=".env", env_prefix="RAGBENCH_", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    return settings
