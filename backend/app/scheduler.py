"""In-process APScheduler (SPEC §4). Runs in the single Uvicorn process (see CLAUDE.md)."""

import logging
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.ingest.celestrak import import_all
from app.models import SatelliteGroup

log = logging.getLogger(__name__)

FIRST_RUN_DELAY = timedelta(seconds=30)  # after start; the 2 h rule in the importer guards repeats


def job_id(group_code: str) -> str:
    return f"celestrak:{group_code}"


def run_group_job(group_code: str) -> None:
    """Scheduler entry point: import one group in its own session; never raises."""
    try:
        with SessionLocal() as db:
            import_all(db, group_codes=[group_code])
    except Exception:
        log.exception("scheduled import of %s failed", group_code)


def sync_jobs(scheduler: BackgroundScheduler, db: Session) -> None:
    """Make the scheduled jobs match the active groups: one job per group, keyed by id."""
    groups = db.scalars(select(SatelliteGroup).where(SatelliteGroup.is_active)).all()
    wanted = {job_id(g.code) for g in groups}
    for job in scheduler.get_jobs():
        if job.id not in wanted:
            job.remove()
    first_run = datetime.now(UTC) + FIRST_RUN_DELAY
    for g in groups:
        scheduler.add_job(
            run_group_job,
            "interval",
            hours=g.refresh_hours,
            args=[g.code],
            id=job_id(g.code),
            replace_existing=True,  # a repeated call never creates a second job
            max_instances=1,
            coalesce=True,
            next_run_time=first_run,
        )


def create_scheduler() -> BackgroundScheduler:
    return BackgroundScheduler(timezone=UTC)
