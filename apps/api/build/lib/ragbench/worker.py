"""Database-backed experiment worker.

PostgreSQL uses SKIP LOCKED so multiple workers can safely compete for queued runs.
A short-lived ``claimed`` state prevents duplicate workers; stale claims are recoverable after
``RAGBENCH_WORKER_CLAIM_TIMEOUT_SECONDS`` if a worker dies before execution starts.
"""

import logging
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select

from ragbench.config import get_settings
from ragbench.db.models import ExperimentRun
from ragbench.db.session import SessionLocal
from ragbench.services.experiments import execute_run
from ragbench.logging_config import configure_logging

settings = get_settings()
configure_logging(settings.environment)
logger = logging.getLogger("ragbench.worker")


def claim_next_run() -> str | None:
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        stale_before = now - timedelta(seconds=settings.worker_claim_timeout_seconds)
        stmt = (
            select(ExperimentRun)
            .where(
                or_(
                    ExperimentRun.status == "queued",
                    and_(ExperimentRun.status == "claimed", ExperimentRun.started_at < stale_before),
                )
            )
            .order_by(ExperimentRun.created_at)
        )
        if not settings.database_url.startswith("sqlite"):
            stmt = stmt.with_for_update(skip_locked=True)
        run = db.scalars(stmt.limit(1)).first()
        if not run:
            return None
        run.status = "claimed"
        run.started_at = now
        db.commit()
        return run.id
    finally:
        db.close()


def main() -> None:
    logger.info("RAGBench worker started")
    while True:
        run_id = claim_next_run()
        if not run_id:
            time.sleep(settings.worker_poll_seconds)
            continue
        logger.info("executing run", extra={"run_id": run_id})
        execute_run(run_id, SessionLocal)


if __name__ == "__main__":
    main()
