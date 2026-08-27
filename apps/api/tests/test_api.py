from ragbench.core.configuration import ExperimentConfig


def test_dataset_question_and_run_lifecycle(client):
    dataset = client.post("/api/datasets", json={"name": "Demo", "description": "test"})
    assert dataset.status_code == 200
    dataset_id = dataset.json()["id"]

    upload = client.post(
        f"/api/datasets/{dataset_id}/documents",
        files=[("files", ("retrieval.txt", b"Hybrid retrieval combines BM25 and vector search.", "text/plain"))],
    )
    assert upload.status_code == 200
    document_id = upload.json()[0]["id"]

    question = client.post(f"/api/datasets/{dataset_id}/questions", json={
        "text": "What does hybrid retrieval combine?",
        "reference_answer": "BM25 and vector search",
        "relevant_document_ids": [document_id],
    })
    assert question.status_code == 200

    cfg = ExperimentConfig.model_validate({
        "name": "API baseline",
        "chunking": {"size": 200, "overlap": 20},
        "embedding": {"backend": "hashing", "model": "hashing"},
        "retrieval": {"strategy": "hybrid", "top_k": 2},
        "reranking": {"enabled": True, "backend": "lexical"},
        "generation": {"provider": "extractive", "model": "baseline", "temperature": 0},
    })
    run = client.post("/api/experiments", json={"dataset_id": dataset_id, "config": cfg.model_dump()})
    assert run.status_code == 200
    run_id = run.json()["id"]
    result = client.get(f"/api/experiments/{run_id}")
    assert result.status_code == 200
    assert result.json()["status"] == "completed"
    assert result.json()["answers"][0]["retrieved"]
    assert result.json()["answers"][0]["query"] == "What does hybrid retrieval combine?"


def test_api_rejects_unsupported_file(client):
    dataset_id = client.post("/api/datasets", json={"name": "Demo"}).json()["id"]
    response = client.post(f"/api/datasets/{dataset_id}/documents", files=[("files", ("bad.exe", b"x", "application/octet-stream"))])
    assert response.status_code == 400


def test_question_csv_import_and_json_export(client):
    dataset_id = client.post("/api/datasets", json={"name": "Import demo"}).json()["id"]
    csv_data = b'question,reference_answer,relevant_document_ids\nWhat is BM25?,A lexical ranker,"[]"\n'
    response = client.post(f"/api/datasets/{dataset_id}/questions/import-file", files={"file": ("questions.csv", csv_data, "text/csv")})
    assert response.status_code == 200
    assert response.json()["imported"] == 1
    exported = client.get(f"/api/datasets/{dataset_id}/questions/export")
    assert exported.status_code == 200
    assert exported.json()[0]["question"] == "What is BM25?"


def _offline_config():
    return ExperimentConfig.model_validate({
        "name": "offline",
        "chunking": {"size": 200, "overlap": 20},
        "embedding": {"backend": "hashing", "model": "hashing"},
        "retrieval": {"strategy": "hybrid", "top_k": 2},
        "reranking": {"enabled": True, "backend": "lexical"},
        "generation": {"provider": "extractive", "model": "baseline", "temperature": 0},
    })


def test_relevance_labels_must_belong_to_dataset(client):
    first = client.post("/api/datasets", json={"name": "First"}).json()["id"]
    second = client.post("/api/datasets", json={"name": "Second"}).json()["id"]
    document_id = client.post(
        f"/api/datasets/{first}/documents",
        files=[("files", ("a.txt", b"alpha retrieval evidence", "text/plain"))],
    ).json()[0]["id"]
    response = client.post(
        f"/api/datasets/{second}/questions",
        json={"text": "Where is alpha?", "relevant_document_ids": [document_id]},
    )
    assert response.status_code == 400


def test_dataset_locks_after_first_experiment(client):
    dataset_id = client.post("/api/datasets", json={"name": "Stable"}).json()["id"]
    document_id = client.post(
        f"/api/datasets/{dataset_id}/documents",
        files=[("files", ("retrieval.txt", b"BM25 ranks lexical matches.", "text/plain"))],
    ).json()[0]["id"]
    client.post(
        f"/api/datasets/{dataset_id}/questions",
        json={"text": "What does BM25 rank?", "relevant_document_ids": [document_id]},
    )
    run = client.post("/api/experiments", json={"dataset_id": dataset_id, "config": _offline_config().model_dump()})
    assert run.status_code == 200
    detail = client.get(f"/api/datasets/{dataset_id}").json()
    assert detail["locked"] is True
    blocked = client.post(
        f"/api/datasets/{dataset_id}/questions",
        json={"text": "Another question"},
    )
    assert blocked.status_code == 409


def test_compare_rejects_different_datasets(client):
    run_ids = []
    for name in ("A", "B"):
        dataset_id = client.post("/api/datasets", json={"name": name}).json()["id"]
        document_id = client.post(
            f"/api/datasets/{dataset_id}/documents",
            files=[("files", ("retrieval.txt", b"Vector retrieval uses embeddings.", "text/plain"))],
        ).json()[0]["id"]
        client.post(
            f"/api/datasets/{dataset_id}/questions",
            json={"text": "What uses embeddings?", "relevant_document_ids": [document_id]},
        )
        run_ids.append(client.post("/api/experiments", json={"dataset_id": dataset_id, "config": _offline_config().model_dump()}).json()["id"])
    response = client.post("/api/experiments/compare", json={"run_ids": run_ids})
    assert response.status_code == 400


def test_text_upload_rejects_binary_signature(client):
    dataset_id = client.post("/api/datasets", json={"name": "Binary"}).json()["id"]
    response = client.post(
        f"/api/datasets/{dataset_id}/documents",
        files=[("files", ("looks-safe.txt", b"text\x00binary", "text/plain"))],
    )
    assert response.status_code == 400


def test_dashboard_counts_all_runs_not_only_recent_window(client):
    from ragbench.db.models import ExperimentRun
    from ragbench.db.session import SessionLocal

    dataset_id = client.post("/api/datasets", json={"name": "Counted"}).json()["id"]
    with SessionLocal() as db:
        db.add_all(
            [
                ExperimentRun(
                    dataset_id=dataset_id,
                    name=f"run-{index}",
                    status="queued",
                    config_snapshot=_offline_config().model_dump(),
                )
                for index in range(55)
            ]
        )
        db.commit()

    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert payload["runs"] == 55
    assert len(payload["recent_runs"]) == 8


def test_text_upload_rejects_late_binary_marker(client):
    dataset_id = client.post("/api/datasets", json={"name": "Binary late"}).json()["id"]
    payload = b"a" * 9000 + b"\x00binary"
    response = client.post(
        f"/api/datasets/{dataset_id}/documents",
        files=[("files", ("late-binary.txt", payload, "text/plain"))],
    )
    assert response.status_code == 400
