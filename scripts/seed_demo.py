"""Seed the synthetic RAGBench demo dataset directly through the ORM."""

import json
from pathlib import Path

from ragbench.db import Base, SessionLocal, engine
from ragbench.db.models import Dataset, Document, Question

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "demo" / "documents"


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(Dataset).filter(Dataset.name == "RAG Evaluation Primer").first()
        if existing:
            print(existing.id)
            return

        dataset = Dataset(
            name="RAG Evaluation Primer",
            description="Synthetic documents about retrieval, reranking, and evaluation.",
        )
        db.add(dataset)
        db.flush()

        doc_ids: dict[str, str] = {}
        for path in sorted(DOCS.glob("*.md")):
            doc = Document(
                dataset_id=dataset.id,
                filename=path.name,
                storage_path=str(path),
                content=path.read_text(encoding="utf-8"),
                size_bytes=path.stat().st_size,
            )
            db.add(doc)
            db.flush()
            doc_ids[path.stem] = doc.id

        data = json.loads((ROOT / "demo" / "questions.json").read_text(encoding="utf-8"))
        label_map = {
            0: [doc_ids["retrieval-foundations"]],
            1: [doc_ids["bm25"]],
            2: [doc_ids["hybrid-and-reranking"]],
            3: [doc_ids["hybrid-and-reranking"]],
            4: [doc_ids["evaluation"]],
            5: [doc_ids["evaluation"]],
        }
        for index, item in enumerate(data["questions"]):
            db.add(
                Question(
                    dataset_id=dataset.id,
                    text=item["question"],
                    reference_answer=item["reference_answer"],
                    relevant_document_ids=label_map[index],
                )
            )

        db.commit()
        print(dataset.id)
    finally:
        db.close()


if __name__ == "__main__":
    main()
