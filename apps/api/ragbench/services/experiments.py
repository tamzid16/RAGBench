from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ragbench.config import get_settings
from ragbench.core.configuration import ExperimentConfig
from ragbench.core.experiment import ExperimentRunner
from ragbench.core.types import EvalQuestion, SourceDocument
from ragbench.db.models import (
    Document,
    ExperimentRun,
    GeneratedAnswer,
    IndexedChunk,
    Question,
    RetrievalResult,
)

logger = logging.getLogger(__name__)


def execute_run(run_id: str, session_factory) -> None:
    db: Session = session_factory()
    try:
        run = db.get(ExperimentRun, run_id)
        if not run or run.status not in {"queued", "claimed"}:
            return

        run.status = "running"
        run.error = None
        run.started_at = datetime.now(timezone.utc)
        run.completed_at = None
        run.progress_current = 0
        db.commit()

        docs = db.scalars(
            select(Document)
            .where(Document.dataset_id == run.dataset_id)
            .order_by(Document.created_at, Document.id)
        ).all()
        questions = db.scalars(
            select(Question)
            .where(Question.dataset_id == run.dataset_id)
            .order_by(Question.created_at, Question.id)
        ).all()
        run.progress_total = len(questions)
        db.commit()
        if not docs:
            raise ValueError("dataset has no documents")
        if not questions:
            raise ValueError("dataset has no evaluation questions")

        config = ExperimentConfig.model_validate(run.config_snapshot)
        source_docs = [SourceDocument(id=doc.id, name=doc.filename, text=doc.content) for doc in docs]
        eval_questions = [
            EvalQuestion(
                id=question.id,
                question=question.text,
                reference_answer=question.reference_answer,
                relevant_document_ids=set(question.relevant_document_ids or []),
            )
            for question in questions
        ]

        def progress(current: int, total: int) -> None:
            run.progress_current = current
            run.progress_total = total
            db.commit()

        settings = get_settings()
        result = ExperimentRunner(
            config,
            settings.ollama_base_url,
            request_timeout_seconds=settings.request_timeout_seconds,
        ).run(source_docs, eval_questions, progress)

        # Defensive idempotency: a run may be retried after an interrupted persistence phase.
        db.execute(delete(IndexedChunk).where(IndexedChunk.run_id == run.id))
        db.execute(delete(GeneratedAnswer).where(GeneratedAnswer.run_id == run.id))
        db.flush()

        for chunk in result["indexed_chunks"]:
            db.add(
                IndexedChunk(
                    run_id=run.id,
                    document_id=chunk["document_id"],
                    ordinal=chunk["ordinal"],
                    text=chunk["text"],
                    embedding=chunk["embedding"],
                    start_char=chunk["start_char"],
                    end_char=chunk["end_char"],
                )
            )
        db.flush()

        for trace in result["traces"]:
            answer = GeneratedAnswer(
                run_id=run.id,
                question_id=trace["question_id"],
                answer=trace["answer"],
                final_context=trace["final_context"],
                expected_answer=trace["expected_answer"],
                metrics=trace["metrics"],
                latency_ms=trace["latency_ms"],
                prompt_tokens=trace["prompt_tokens"],
                completion_tokens=trace["completion_tokens"],
                model=trace["model"],
            )
            db.add(answer)
            db.flush()
            pre_rank = {item["chunk_id"]: item["rank"] for item in trace["pre_rerank"]}
            for item in trace["retrieved"]:
                db.add(
                    RetrievalResult(
                        answer_id=answer.id,
                        chunk_id=item["chunk_id"],
                        document_id=item["document_id"],
                        document_name=item["document_name"],
                        text=item["text"],
                        rank=item["rank"],
                        score=item["score"],
                        vector_score=item["vector_score"],
                        bm25_score=item["bm25_score"],
                        rerank_score=item["rerank_score"],
                        pre_rerank_rank=pre_rank.get(item["chunk_id"]),
                        start_char=item["start_char"],
                        end_char=item["end_char"],
                    )
                )

        run.aggregate_metrics = result["aggregate"]
        run.status = "completed"
        run.progress_current = len(questions)
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
    except Exception as exc:
        logger.exception("experiment run failed", extra={"run_id": run_id})
        db.rollback()
        run = db.get(ExperimentRun, run_id)
        if run:
            run.status = "failed"
            run.error = _safe_error(exc)
            run.completed_at = datetime.now(timezone.utc)
            db.commit()
    finally:
        db.close()


def _safe_error(exc: Exception) -> str:
    message = str(exc).strip() or exc.__class__.__name__
    return message[:1000]
