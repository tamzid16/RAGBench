from __future__ import annotations

import csv
import io
import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, selectinload

from ragbench.api.schemas import (
    CompareRequest,
    ConfigCreate,
    DatasetCreate,
    QuestionCreate,
    QuestionImport,
    RunCreate,
)
from ragbench.config import get_settings
from ragbench.core.configuration import ExperimentConfig
from ragbench.core.parsing import ALLOWED_SUFFIXES, parse_document
from ragbench.db.models import Configuration, Dataset, Document, ExperimentRun, GeneratedAnswer, Question
from ragbench.db.session import SessionLocal, get_db
from ragbench.services.experiments import execute_run

router = APIRouter()
settings = get_settings()
_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._ -]+")
_MAX_IMPORT_QUESTIONS = 1000


def dataset_or_404(db: Session, dataset_id: str) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(404, "dataset not found")
    return dataset


def run_or_404(db: Session, run_id: str) -> ExperimentRun:
    run = db.get(ExperimentRun, run_id)
    if not run:
        raise HTTPException(404, "experiment not found")
    return run


def dataset_is_locked(db: Session, dataset_id: str) -> bool:
    return bool(db.scalar(select(func.count()).select_from(ExperimentRun).where(ExperimentRun.dataset_id == dataset_id)))


def ensure_dataset_mutable(db: Session, dataset_id: str) -> None:
    if dataset_is_locked(db, dataset_id):
        raise HTTPException(
            409,
            "dataset is locked because experiment runs reference it; delete those runs or create a new dataset",
        )


def validate_relevance_labels(db: Session, dataset_id: str, document_ids: list[str]) -> None:
    if not document_ids:
        return
    valid_ids = set(
        db.scalars(
            select(Document.id).where(
                Document.dataset_id == dataset_id,
                Document.id.in_(document_ids),
            )
        ).all()
    )
    unknown = [document_id for document_id in document_ids if document_id not in valid_ids]
    if unknown:
        raise HTTPException(400, "relevance labels must reference documents in the same dataset")


def safe_filename(value: str | None) -> str:
    name = Path(value or "document").name.strip()
    name = _SAFE_FILENAME.sub("_", name).strip(" .")
    return name[:180] or "document"


def _remove_uploaded_path(path_value: str) -> None:
    path = Path(path_value)
    try:
        resolved = path.resolve()
        upload_root = settings.upload_dir.resolve()
        if resolved.is_relative_to(upload_root) and resolved.is_file():
            resolved.unlink(missing_ok=True)
    except (OSError, RuntimeError):
        return


@router.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(503, "database unavailable") from exc
    return {"status": "ok", "service": "ragbench"}


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    datasets = db.scalar(select(func.count()).select_from(Dataset)) or 0
    documents = db.scalar(select(func.count()).select_from(Document)) or 0
    questions = db.scalar(select(func.count()).select_from(Question)) or 0
    total_runs = db.scalar(select(func.count()).select_from(ExperimentRun)) or 0
    completed_count = db.scalar(
        select(func.count()).select_from(ExperimentRun).where(ExperimentRun.status == "completed")
    ) or 0
    metric_rows = db.scalars(
        select(ExperimentRun.aggregate_metrics).where(
            ExperimentRun.status == "completed",
            ExperimentRun.aggregate_metrics.is_not(None),
        )
    ).all()
    recent_runs = db.scalars(
        select(ExperimentRun).order_by(ExperimentRun.created_at.desc()).limit(50)
    ).all()

    def metric_average(name: str) -> float | None:
        values = [row.get(name) for row in metric_rows if row and row.get(name) is not None]
        return sum(values) / len(values) if values else None

    return {
        "datasets": datasets,
        "documents": documents,
        "questions": questions,
        "runs": total_runs,
        "completed_runs": completed_count,
        "avg_hit_rate": metric_average("hit_rate"),
        "avg_latency_ms": metric_average("latency_ms"),
        "recent_runs": [serialize_run(run) for run in recent_runs[:8]],
    }


@router.post("/datasets")
def create_dataset(payload: DatasetCreate, db: Session = Depends(get_db)):
    dataset = Dataset(name=payload.name, description=payload.description)
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return serialize_dataset(dataset, locked=False)


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)):
    items = db.scalars(
        select(Dataset)
        .options(selectinload(Dataset.documents), selectinload(Dataset.questions))
        .order_by(Dataset.created_at.desc())
    ).all()
    locked_ids = set(db.scalars(select(ExperimentRun.dataset_id).distinct()).all())
    return [serialize_dataset(item, locked=item.id in locked_ids) for item in items]


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    dataset = db.scalar(
        select(Dataset)
        .where(Dataset.id == dataset_id)
        .options(selectinload(Dataset.documents), selectinload(Dataset.questions))
    )
    if not dataset:
        raise HTTPException(404, "dataset not found")
    return {
        **serialize_dataset(dataset, locked=dataset_is_locked(db, dataset_id)),
        "documents": [
            {"id": doc.id, "filename": doc.filename, "size_bytes": doc.size_bytes, "created_at": doc.created_at}
            for doc in dataset.documents
        ],
        "questions": [
            {
                "id": question.id,
                "text": question.text,
                "reference_answer": question.reference_answer,
                "relevant_document_ids": question.relevant_document_ids,
            }
            for question in dataset.questions
        ],
    }


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: str, db: Session = Depends(get_db)):
    dataset = db.scalar(
        select(Dataset).where(Dataset.id == dataset_id).options(selectinload(Dataset.documents))
    )
    if not dataset:
        raise HTTPException(404, "dataset not found")
    paths = [doc.storage_path for doc in dataset.documents]
    db.delete(dataset)
    db.commit()
    for path in paths:
        _remove_uploaded_path(path)
    target_dir = settings.upload_dir / dataset_id
    if target_dir.exists():
        shutil.rmtree(target_dir, ignore_errors=True)


@router.post("/datasets/{dataset_id}/documents")
def upload_documents(
    dataset_id: str,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    dataset_or_404(db, dataset_id)
    ensure_dataset_mutable(db, dataset_id)
    if not files:
        raise HTTPException(400, "select at least one document")
    if len(files) > 50:
        raise HTTPException(400, "maximum 50 files per upload")

    target_dir = settings.upload_dir / dataset_id
    target_dir.mkdir(parents=True, exist_ok=True)
    created_paths: list[Path] = []
    uploaded: list[Document] = []
    batch_size = 0
    try:
        for file in files:
            filename = safe_filename(file.filename)
            suffix = Path(filename).suffix.lower()
            if suffix not in ALLOWED_SUFFIXES:
                raise HTTPException(400, f"unsupported document type: {suffix or 'none'}")
            path = target_dir / f"{uuid.uuid4().hex}-{filename}"
            created_paths.append(path)
            size = 0
            with path.open("wb") as out:
                while chunk := file.file.read(1024 * 1024):
                    size += len(chunk)
                    batch_size += len(chunk)
                    if batch_size > settings.max_batch_upload_mb * 1024 * 1024:
                        raise HTTPException(413, "upload batch exceeds total size limit")
                    if size > settings.max_upload_mb * 1024 * 1024:
                        raise HTTPException(413, f"{filename} exceeds upload limit")
                    out.write(chunk)
            try:
                text = parse_document(path)
            except Exception as exc:
                raise HTTPException(400, f"could not parse {filename}: {exc}") from exc
            if not text:
                raise HTTPException(400, f"{filename} contains no extractable text")
            if len(text) > settings.max_extracted_chars:
                raise HTTPException(413, f"{filename} contains too much extracted text")
            doc = Document(
                dataset_id=dataset_id,
                filename=filename,
                storage_path=str(path),
                content=text,
                size_bytes=size,
            )
            db.add(doc)
            db.flush()
            uploaded.append(doc)
        db.commit()
    except Exception:
        db.rollback()
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise
    return [{"id": doc.id, "filename": doc.filename, "size_bytes": doc.size_bytes} for doc in uploaded]


@router.delete("/datasets/{dataset_id}/documents/{document_id}", status_code=204)
def delete_document(dataset_id: str, document_id: str, db: Session = Depends(get_db)):
    dataset_or_404(db, dataset_id)
    ensure_dataset_mutable(db, dataset_id)
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.dataset_id == dataset_id)
    )
    if not document:
        raise HTTPException(404, "document not found")
    path = document.storage_path
    db.delete(document)
    db.commit()
    _remove_uploaded_path(path)


@router.post("/datasets/{dataset_id}/questions")
def add_question(dataset_id: str, payload: QuestionCreate, db: Session = Depends(get_db)):
    dataset_or_404(db, dataset_id)
    ensure_dataset_mutable(db, dataset_id)
    validate_relevance_labels(db, dataset_id, payload.relevant_document_ids)
    question = Question(
        dataset_id=dataset_id,
        text=payload.text,
        reference_answer=payload.reference_answer,
        relevant_document_ids=payload.relevant_document_ids,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return serialize_question(question)


@router.delete("/datasets/{dataset_id}/questions/{question_id}", status_code=204)
def delete_question(dataset_id: str, question_id: str, db: Session = Depends(get_db)):
    dataset_or_404(db, dataset_id)
    ensure_dataset_mutable(db, dataset_id)
    question = db.scalar(
        select(Question).where(Question.id == question_id, Question.dataset_id == dataset_id)
    )
    if not question:
        raise HTTPException(404, "question not found")
    db.delete(question)
    db.commit()


@router.post("/datasets/{dataset_id}/questions/import")
def import_questions(dataset_id: str, payload: QuestionImport, db: Session = Depends(get_db)):
    dataset_or_404(db, dataset_id)
    ensure_dataset_mutable(db, dataset_id)
    referenced_document_ids = sorted(
        {document_id for question in payload.questions for document_id in question.relevant_document_ids}
    )
    validate_relevance_labels(db, dataset_id, referenced_document_ids)
    rows = [
        Question(
            dataset_id=dataset_id,
            text=question.text,
            reference_answer=question.reference_answer,
            relevant_document_ids=question.relevant_document_ids,
        )
        for question in payload.questions
    ]
    db.add_all(rows)
    db.commit()
    return {"imported": len(rows)}


@router.post("/datasets/{dataset_id}/questions/import-file")
def import_questions_file(
    dataset_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    dataset_or_404(db, dataset_id)
    ensure_dataset_mutable(db, dataset_id)
    filename = safe_filename(file.filename or "questions.json")
    raw = file.file.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(413, "question import file exceeds 2 MB")
    try:
        payloads = _parse_question_import(filename, raw)
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(400, f"invalid question import: {exc}") from exc
    if not payloads:
        raise HTTPException(400, "question import contains no rows")
    if len(payloads) > _MAX_IMPORT_QUESTIONS:
        raise HTTPException(400, f"question import is limited to {_MAX_IMPORT_QUESTIONS} rows")
    referenced_document_ids = sorted(
        {document_id for question in payloads for document_id in question.relevant_document_ids}
    )
    validate_relevance_labels(db, dataset_id, referenced_document_ids)
    rows = [
        Question(
            dataset_id=dataset_id,
            text=question.text,
            reference_answer=question.reference_answer,
            relevant_document_ids=question.relevant_document_ids,
        )
        for question in payloads
    ]
    db.add_all(rows)
    db.commit()
    return {"imported": len(rows)}


@router.get("/datasets/{dataset_id}/questions/export")
def export_questions(
    dataset_id: str,
    format: Literal["json", "csv"] = "json",
    db: Session = Depends(get_db),
):
    dataset_or_404(db, dataset_id)
    questions = db.scalars(
        select(Question)
        .where(Question.dataset_id == dataset_id)
        .order_by(Question.created_at, Question.id)
    ).all()
    rows = [
        {
            "question": question.text,
            "reference_answer": question.reference_answer or "",
            "relevant_document_ids": question.relevant_document_ids or [],
        }
        for question in questions
    ]
    if format == "csv":
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(["question", "reference_answer", "relevant_document_ids"])
        for row in rows:
            writer.writerow(
                [row["question"], row["reference_answer"], json.dumps(row["relevant_document_ids"])]
            )
        return StreamingResponse(
            iter([stream.getvalue()]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=questions.csv"},
        )
    return rows


@router.post("/configurations")
def save_configuration(payload: ConfigCreate, db: Session = Depends(get_db)):
    item = Configuration(name=payload.config.name, payload=payload.config.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return serialize_configuration(item)


@router.get("/configurations")
def list_configurations(db: Session = Depends(get_db)):
    items = db.scalars(select(Configuration).order_by(Configuration.created_at.desc())).all()
    return [serialize_configuration(item) for item in items]


@router.delete("/configurations/{configuration_id}", status_code=204)
def delete_configuration(configuration_id: str, db: Session = Depends(get_db)):
    item = db.get(Configuration, configuration_id)
    if not item:
        raise HTTPException(404, "configuration not found")
    db.delete(item)
    db.commit()


@router.post("/experiments")
def create_run(
    payload: RunCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    dataset = db.scalar(
        select(Dataset)
        .where(Dataset.id == payload.dataset_id)
        .options(selectinload(Dataset.documents), selectinload(Dataset.questions))
    )
    if not dataset:
        raise HTTPException(404, "dataset not found")
    if not dataset.documents:
        raise HTTPException(400, "dataset must contain at least one document")
    if not dataset.questions:
        raise HTTPException(400, "dataset must contain at least one evaluation question")

    config = payload.config
    if payload.configuration_id:
        saved = db.get(Configuration, payload.configuration_id)
        if not saved:
            raise HTTPException(404, "configuration not found")
        if payload.config is not None:
            raise HTTPException(400, "provide either config or configuration_id, not both")
        config = ExperimentConfig.model_validate(saved.payload)
    if not config:
        raise HTTPException(400, "provide config or configuration_id")

    run = ExperimentRun(
        dataset_id=payload.dataset_id,
        configuration_id=payload.configuration_id,
        name=payload.name or config.name,
        config_snapshot=config.model_dump(),
        status="queued",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    if settings.execution_mode == "inprocess":
        background.add_task(execute_run, run.id, SessionLocal)
    return serialize_run(run)


@router.get("/experiments")
def list_runs(db: Session = Depends(get_db)):
    runs = db.scalars(select(ExperimentRun).order_by(ExperimentRun.created_at.desc())).all()
    return [serialize_run(run) for run in runs]


@router.get("/experiments/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db)):
    run = db.scalar(
        select(ExperimentRun)
        .where(ExperimentRun.id == run_id)
        .options(selectinload(ExperimentRun.answers).selectinload(GeneratedAnswer.retrieval_results))
    )
    if not run:
        raise HTTPException(404, "experiment not found")
    question_rows = db.scalars(
        select(Question)
        .where(Question.dataset_id == run.dataset_id)
        .order_by(Question.created_at, Question.id)
    ).all()
    question_map = {question.id: question.text for question in question_rows}
    question_order = {question.id: index for index, question in enumerate(question_rows)}
    return {
        **serialize_run(run),
        "answers": [
            {
                "id": answer.id,
                "question_id": answer.question_id,
                "query": question_map.get(answer.question_id, ""),
                "answer": answer.answer,
                "expected_answer": answer.expected_answer,
                "final_context": answer.final_context,
                "metrics": answer.metrics,
                "latency_ms": answer.latency_ms,
                "prompt_tokens": answer.prompt_tokens,
                "completion_tokens": answer.completion_tokens,
                "model": answer.model,
                "retrieved": [
                    {
                        "chunk_id": result.chunk_id,
                        "document_id": result.document_id,
                        "document_name": result.document_name,
                        "text": result.text,
                        "rank": result.rank,
                        "score": result.score,
                        "vector_score": result.vector_score,
                        "bm25_score": result.bm25_score,
                        "rerank_score": result.rerank_score,
                        "pre_rerank_rank": result.pre_rerank_rank,
                        "start_char": result.start_char,
                        "end_char": result.end_char,
                    }
                    for result in sorted(answer.retrieval_results, key=lambda item: item.rank)
                ],
            }
            for answer in sorted(run.answers, key=lambda item: question_order.get(item.question_id, len(question_order)))
        ],
    }


@router.delete("/experiments/{run_id}", status_code=204)
def delete_run(run_id: str, db: Session = Depends(get_db)):
    run = run_or_404(db, run_id)
    if run.status in {"running", "claimed"}:
        raise HTTPException(409, "running experiments cannot be deleted")
    db.delete(run)
    db.commit()


@router.post("/experiments/compare")
def compare_runs(payload: CompareRequest, db: Session = Depends(get_db)):
    runs = db.scalars(select(ExperimentRun).where(ExperimentRun.id.in_(payload.run_ids))).all()
    by_id = {run.id: run for run in runs}
    if len(by_id) != len(payload.run_ids):
        raise HTTPException(404, "one or more runs not found")
    dataset_ids = {run.dataset_id for run in runs}
    if len(dataset_ids) != 1:
        raise HTTPException(400, "comparison runs must use the same dataset")
    if any(run.status != "completed" for run in runs):
        raise HTTPException(400, "only completed runs can be compared")
    return [serialize_run(by_id[run_id]) for run_id in payload.run_ids]


def _parse_question_import(filename: str, raw: bytes) -> list[QuestionCreate]:
    text = raw.decode("utf-8")
    if filename.lower().endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "question" not in reader.fieldnames:
            raise ValueError("CSV requires a 'question' column")
        payloads: list[QuestionCreate] = []
        for row_number, row in enumerate(reader, 2):
            try:
                labels_value = json.loads(row.get("relevant_document_ids") or "[]")
                if not isinstance(labels_value, list) or not all(isinstance(item, str) for item in labels_value):
                    raise ValueError("relevant_document_ids must be a JSON array of document IDs")
                payloads.append(
                    QuestionCreate(
                        text=row.get("question") or "",
                        reference_answer=row.get("reference_answer") or None,
                        relevant_document_ids=labels_value,
                    )
                )
            except Exception as exc:
                raise ValueError(f"invalid CSV row {row_number}: {exc}") from exc
        return payloads
    if filename.lower().endswith(".json"):
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("questions", [])
        if not isinstance(data, list):
            raise ValueError("JSON must be a list or an object with a questions list")
        return [
            QuestionCreate.model_validate(
                {
                    "text": item.get("question") or item.get("text"),
                    "reference_answer": item.get("reference_answer"),
                    "relevant_document_ids": item.get("relevant_document_ids", []),
                }
            )
            for item in data
            if isinstance(item, dict)
        ]
    raise ValueError("use .json or .csv")


def serialize_question(question: Question) -> dict:
    return {
        "id": question.id,
        "text": question.text,
        "reference_answer": question.reference_answer,
        "relevant_document_ids": question.relevant_document_ids,
    }


def serialize_configuration(item: Configuration) -> dict:
    return {"id": item.id, "name": item.name, "payload": item.payload, "created_at": item.created_at}


def serialize_dataset(dataset: Dataset, locked: bool = False) -> dict:
    return {
        "id": dataset.id,
        "name": dataset.name,
        "description": dataset.description,
        "created_at": dataset.created_at,
        "document_count": len(dataset.documents) if "documents" in dataset.__dict__ else 0,
        "question_count": len(dataset.questions) if "questions" in dataset.__dict__ else 0,
        "locked": locked,
    }


def serialize_run(run: ExperimentRun) -> dict:
    return {
        "id": run.id,
        "dataset_id": run.dataset_id,
        "configuration_id": run.configuration_id,
        "name": run.name,
        "status": run.status,
        "config": run.config_snapshot,
        "aggregate_metrics": run.aggregate_metrics,
        "error": run.error,
        "progress_current": run.progress_current,
        "progress_total": run.progress_total,
        "created_at": run.created_at,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
    }
