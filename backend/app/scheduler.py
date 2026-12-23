"""In-process APScheduler (SPEC §4). Runs in the single Uvicorn process."""

import logging
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.ingest import open_meteo
from app.ingest.celestrak import import_all
from app.models import SatelliteGroup

log = logging.getLogger(__name__)

FIRST_RUN_DELAY = timedelta(seconds=30)  # after start; the importers' interval rules guard repeats
WEATHER_REFRESH_HOURS = 3
TICK_JOB_ID = "tick"
# While the Mac sleeps, the Docker VM's clock stops: the scheduler's wait stalls and wakes up
# late. Without a grace limit a late job still runs (once, coalesced) instead of being dropped as
# "missed"; the importers' own interval checks keep the CelesTrak limit per group.
JOB_DEFAULTS = {"misfire_grace_time": None, "coalesce": True, "max_instances": 1}


def job_id(group_code: str) -> str:
    return f"celestrak:{group_code}"


def run_group_job(group_code: str) -> None:
    """Scheduler entry point: import one group in its own session; never raises."""
    try:
        with SessionLocal() as db:
            import_all(db, group_codes=[group_code])
    except Exception:
        log.exception("scheduled import of %s failed", group_code)


def run_weather_job() -> None:
    """Scheduler entry point: import forecasts for all location cells; never raises."""
    try:
        with SessionLocal() as db:
            open_meteo.import_forecasts(db)
    except Exception:
        log.exception("scheduled weather import failed")


def tick() -> None:
    """No-op: a run every minute makes the scheduler re-check due jobs against the wall clock."""


def sync_jobs(scheduler: BackgroundScheduler, db: Session) -> None:
    """Make the scheduled jobs match: one per active group plus the weather job, keyed by id."""
    groups = db.scalars(select(SatelliteGroup).where(SatelliteGroup.is_active)).all()
    wanted = {job_id(g.code) for g in groups} | {open_meteo.SOURCE, TICK_JOB_ID}
    for job in scheduler.get_jobs():
        if job.id not in wanted:
            job.remove()
    first_run = datetime.now(UTC) + FIRST_RUN_DELAY
    for g in groups:
        # An unchanged job keeps its next run time: editing one group must not run all of them.
        job = scheduler.get_job(job_id(g.code))
        if job is not None and job.trigger.interval == timedelta(hours=g.refresh_hours):
            continue
        scheduler.add_job(
            run_group_job,
            "interval",
            hours=g.refresh_hours,
            args=[g.code],
            id=job_id(g.code),
            replace_existing=True,  # a repeated call never creates a second job
            next_run_time=first_run,
        )
    if scheduler.get_job(TICK_JOB_ID) is None:
        scheduler.add_job(tick, "interval", minutes=1, id=TICK_JOB_ID, replace_existing=True)
    if scheduler.get_job(open_meteo.SOURCE) is not None:
        return
    scheduler.add_job(
        run_weather_job,
        "interval",
        hours=WEATHER_REFRESH_HOURS,
        id=open_meteo.SOURCE,
        replace_existing=True,
        next_run_time=first_run,
    )


def create_scheduler() -> BackgroundScheduler:
    return BackgroundScheduler(timezone=UTC, job_defaults=JOB_DEFAULTS)
