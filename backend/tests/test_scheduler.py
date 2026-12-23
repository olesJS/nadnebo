import threading
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.scheduler import TICK_JOB_ID, create_scheduler, sync_jobs


def test_late_job_runs_instead_of_being_missed() -> None:
    """After the host sleeps, a job hours past its run time must still run (once)."""
    scheduler = create_scheduler()
    scheduler.start()
    ran = threading.Event()
    calls: list[int] = []

    def job() -> None:
        calls.append(1)
        ran.set()

    try:
        scheduler.add_job(
            job, "interval", hours=6, next_run_time=datetime.now(UTC) - timedelta(hours=20)
        )
        assert ran.wait(5)
        assert calls == [1]  # coalesced: the missed runs collapse into one
    finally:
        scheduler.shutdown(wait=False)


def test_sync_jobs_sets_no_grace_limit_and_keeps_tick(db: Session) -> None:
    scheduler = create_scheduler()
    scheduler.start(paused=True)
    try:
        sync_jobs(scheduler, db)
        sync_jobs(scheduler, db)  # a repeated sync keeps the tick job and adds no duplicate
        jobs = scheduler.get_jobs()
        tick = scheduler.get_job(TICK_JOB_ID)
        assert tick is not None
        assert tick.trigger.interval == timedelta(minutes=1)
        assert len({j.id for j in jobs}) == len(jobs)
        assert all(j.misfire_grace_time is None and j.coalesce for j in jobs)
    finally:
        scheduler.shutdown(wait=False)
