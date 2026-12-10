"""Best nights for a club event (SPEC §3 М5, F15).

A candidate is an evening of the requested range with the event held at the same wall-clock
hours in Kyiv. Only nights that both the weather forecast and the 7-day pass prediction cover
can be ranked.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.astro_core.night import event_night_score
from app.models import Location, PassPrediction
from app.schemas.events import SuggestedNight
from app.services import night, passes

LOCAL_TZ = ZoneInfo("Europe/Kyiv")
BRIGHT_MAG = 3.0
FORECAST_MAX_AGE = timedelta(hours=3)  # the period of the scheduled weather import
HORIZON = timedelta(days=7)  # F1
DEFAULT_BORTLE = 4  # for a place the organizer has no saved location at


def utcnow() -> datetime:
    return datetime.now(UTC)


def event_window(evening: date, start: time, end: time) -> tuple[datetime, datetime]:
    """UTC interval of an event held on `evening` from `start` to `end`, Kyiv wall clock.

    A start before noon belongs to the night after the evening; an end not later than the start
    falls on the next day.
    """
    day = evening + timedelta(days=1) if start < time(12) else evening
    end_day = day + timedelta(days=1) if end <= start else day
    return (
        datetime.combine(day, start, LOCAL_TZ).astimezone(UTC),
        datetime.combine(end_day, end, LOCAL_TZ).astimezone(UTC),
    )


def _site(db: Session, user_id: int, cell: str) -> tuple[int, int]:
    """Bortle class and elevation from the user's own location in the cell, if there is one."""
    location = db.scalar(
        select(Location)
        .where(Location.user_id == user_id, Location.grid_cell == cell)
        .order_by(Location.id)
        .limit(1)
    )
    if location is None:
        return DEFAULT_BORTLE, 0
    return location.bortle, location.elevation_m


def _bright_passes(db: Session, cell: str, start: datetime, end: datetime) -> int:
    """P of F15: passes whose visible part overlaps [start, end)."""
    return db.scalar(
        select(func.count())
        .select_from(PassPrediction)
        .where(
            PassPrediction.grid_cell == cell,
            PassPrediction.vis_start_at < end,
            PassPrediction.vis_end_at > start,
            PassPrediction.min_magnitude < BRIGHT_MAG,  # unknown brightness does not count
        )
    )


def suggest_dates(
    db: Session,
    user_id: int,
    lat: float,
    lon: float,
    first: date,
    last: date,
    start: time,
    end: time,
) -> list[SuggestedNight]:
    """Nights of [first, last] ranked by F15, best first (ties: the earlier night)."""
    now = utcnow()
    candidates = {}
    # Bounded by the horizon, not by the requested range.
    evening = max(first, now.astimezone(LOCAL_TZ).date() - timedelta(days=1))
    while evening <= last:
        window = event_window(evening, start, end)
        if window[1] > now + HORIZON:
            break
        if window[0] > now:
            candidates[evening] = window
        evening += timedelta(days=1)
    if not candidates:
        return []

    cell = passes.grid_cell(lat, lon)
    bortle, elevation_m = _site(db, user_id, cell)
    _, scores = night.score_point(
        db,
        lat,
        lon,
        elevation_m,
        bortle,
        cell,
        list(candidates),
        now,
        max_age=FORECAST_MAX_AGE,
    )
    passes.ensure_cell(db, cell, now)

    found = []
    for score in scores:
        q = score.quality.q
        if q is None:  # no forecast for the dark time
            continue
        starts_at, ends_at = candidates[score.evening]
        count = _bright_passes(db, cell, starts_at, ends_at)
        found.append(
            SuggestedNight(
                date=score.evening,
                starts_at=starts_at,
                ends_at=ends_at,
                q=round(q, 1),
                bright_passes=count,
                score=round(event_night_score(q, count), 1),  # F15
            )
        )
    return sorted(found, key=lambda n: (-n.score, n.date))
