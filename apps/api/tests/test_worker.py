from datetime import datetime, timedelta, timezone

from ragbench.core.configuration import ExperimentConfig
from ragbench.db.models import Dataset, ExperimentRun
from ragbench.db.session import SessionLocal
from ragbench.worker import claim_next_run


def _worker_config() -> ExperimentConfig:
    return ExperimentConfig.model_validate(
        {
            "embedding": {"backend": "hashing"},
            "reranking": {"backend": "lexical"},
            "generation": {"provider": "extractive"},
        }
    )


def test_worker_claims_oldest_queued_run():
    db = SessionLocal()
    try:
        dataset = Dataset(name="worker", description="")
        db.add(dataset)
        db.flush()
        cfg = _worker_config()
        first = ExperimentRun(
            dataset_id=dataset.id,
            name="first",
            config_snapshot=cfg.model_dump(),
            status="queued",
        )
        second = ExperimentRun(
            dataset_id=dataset.id,
            name="second",
            config_snapshot=cfg.model_dump(),
            status="queued",
        )
        db.add_all([first, second])
        db.commit()
        first_id = first.id
    finally:
        db.close()

    claimed = claim_next_run()
    assert claimed == first_id

    db = SessionLocal()
    try:
        assert db.get(ExperimentRun, first_id).status == "claimed"
    finally:
        db.close()


def test_worker_recovers_stale_claim():
    db = SessionLocal()
    try:
        dataset = Dataset(name="stale", description="")
        db.add(dataset)
        db.flush()
        stale = ExperimentRun(
            dataset_id=dataset.id,
            name="stale-run",
            config_snapshot=_worker_config().model_dump(),
            status="claimed",
            started_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add(stale)
        db.commit()
        stale_id = stale.id
    finally:
        db.close()

    assert claim_next_run() == stale_id
