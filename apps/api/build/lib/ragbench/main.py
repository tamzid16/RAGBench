from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ragbench.api.routes import router
from ragbench.config import get_settings
from ragbench.db import Base, engine
from ragbench.logging_config import configure_logging

settings = get_settings()
configure_logging(settings.environment)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.environment in {"development", "test"} and settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="RAGBench API",
    version="0.1.0",
    description="RAG evaluation and experimentation API",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(router, prefix=settings.api_prefix)
