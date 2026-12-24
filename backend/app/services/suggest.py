"""Best nights for a club event.

A candidate is an evening of the requested range with the event held at the same wall-clock
hours in Kyiv. Only nights that both the weather forecast and the 7-day pass prediction cover
can be ranked.
"""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.astro_core.night import event_night_score
from app.core.localtime import LOCAL_TZ
from app.models import PassPrediction
from app.schemas.events import SuggestedNight
from app.services import night, passes

BRIGHT_MAG = 3.0
HORIZON = timedelta(days=7)  # the pass prediction horizon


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


def _bright_passes(db: Session, cell: str, start: datetime, end: datetime) -> int:
    """Number of bright passes whose visible part overlaps [start, end)."""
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
    """Nights of [first, last] ranked by score, best first (ties: the earlier night).

    Nights with less than FULL_WEATHER_SHARE of the dark time forecast come last.
    """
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
    bortle, elevation_m = night.site(db, user_id, cell)
    _, scores = night.score_point(
        db,
        lat,
        lon,
        elevation_m,
        bortle,
        cell,
        list(candidates),
        now,
        max_age=night.FORECAST_MAX_AGE,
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
                weather_share=round(score.weather_share, 3),
                bright_passes=count,
                score=round(event_night_score(q, count), 1),
            )
        )
    # A night the forecast covers only in part goes after the fully covered ones.
    return sorted(
        found,
        key=lambda n: (n.weather_share < night.FULL_WEATHER_SHARE, -n.score, n.date),
    )
